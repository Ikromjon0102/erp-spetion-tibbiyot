"""Bog'cha boshlang'ich ma'lumotini kiritish (org/bogcha_import.py). Ism va telefonlar — to'qima."""
import datetime
import tempfile
from decimal import Decimal
from pathlib import Path

from django.test import TestCase, override_settings
from openpyxl import Workbook

from academics.models import Group, Teaching
from accounts.models import Student, User
from billing.models import BillingSettings, Charge, StudentDiscount
from org import bogcha_import as bi
from org.models import Branch, Organization


def workbook(path):
    wb = Workbook()
    wb.active.title = 'Umumiy'
    g = wb.create_sheet('2-guruh')
    g.append(["2-guruh (3 yoshli) — bolalar ro'yxati"])
    g.append(['Ustozlar: Karimova Nodira , Olimova Sevara'])
    g.append(['№', 'Familiya, ism'])
    g.append([1, 'Sobirov Anvar', datetime.datetime(2024, 8, 12), '', None, None, 'Sobirov Ali', '90 000 00 11', 695000, None, 695000])
    g.append([2, 'Sobirova Laylo 10 %', datetime.datetime(2023, 11, 9), '', None, None, None, '90 000 00 11', 695000, 600000, 95000])
    g.append([3, 'Rahimov Bekzod 30 %', None, '', None, None, None, None, 695000])
    g.append([4, None, None, None, None, None, None, '90 000 00 12'])
    g.append([5, 'test ', None, None, None, None, None, None, 695000, 500000, 'ketdi'])
    g.append([None, 'JAMI'])
    e = wb.create_sheet('8-guruh')
    e.append(['8-guruh (8-guruh) — bolalar'])
    e.append(['Ustozlar:  , '])
    x = wb.create_sheet('Xodimlar')
    x.append(["Xodimlar ro'yxati"])
    x.append(['№', 'F.I.Sh', 'Biriktirilgan guruh'])
    x.append([1, None, '—'])
    x.append([2, 'Aliyeva Mohira', 'mudira', '90 000 00 21'])
    x.append([3, 'Karimova Nodira', '3 yoshli', '90 000 00 22'])
    x.append([4, 'Toshev Botir', '—'])
    wb.save(path)


@override_settings(PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])
class BogchaImportTests(TestCase):
    def setUp(self):
        self.org = Organization.objects.create(name="Sinov bog'cha", kind='kindergarten')
        self.br = Branch.objects.create(organization=self.org, name='Asosiy')
        cfg = BillingSettings.get(self.org)
        cfg.monthly_price, cfg.billing_start = 1_200_000, bi.START
        cfg.save()
        path = Path(tempfile.mkdtemp()) / 'bogcha.xlsx'
        workbook(path)
        self.data = bi.parse(path)

    def test_parse(self):
        self.assertEqual([g['name'] for g in self.data['groups']], ['2-guruh (3 yoshli)'])      # bo'sh 8-guruh ochilmaydi
        g = self.data['groups'][0]
        self.assertEqual((g['price'], g['teachers']), (695000, ['Karimova Nodira', 'Olimova Sevara']))
        self.assertEqual([(k['last'], k['first'], k['discount']) for k in g['kids']],
                         [('Sobirov', 'Anvar', 0), ('Sobirova', 'Laylo', 10), ('Rahimov', 'Bekzod', 30)])
        self.assertEqual(len(self.data['skipped']), 2)                                         # ismsiz qator va «ketdi»
        self.assertEqual([(s['last'], s['role']) for s in self.data['staff']],
                         [('Aliyeva', 'head'), ('Karimova', 'teacher'), ('Toshev', 'teacher')])

    def test_dry_run_writes_nothing(self):
        report = bi.apply(self.data, commit=False)
        self.assertEqual((report['groups_new'], report['kids_new'], report['discounts']), (1, 3, 2))
        self.assertFalse(Group.objects.filter(branch=self.br).exists())
        self.assertFalse(User.objects.filter(last_name='Toshev').exists())

    def test_commit(self):
        report = bi.apply(self.data, commit=True)
        group = Group.objects.get(branch=self.br)
        self.assertEqual((group.name, group.monthly_price), ('2-guruh (3 yoshli)', Decimal(695000)))
        self.assertEqual({t.teacher.last_name for t in Teaching.objects.filter(group=group)}, {'Karimova', 'Olimova'})
        self.assertIn("Olimova Sevara (faqat guruh varag'ida)", report['staff_no_phone'])
        head = User.objects.get(last_name='Aliyeva')
        self.assertEqual((head.role, head.staff_profile.position.name, head.staff_profile.is_active), ('staff', 'Filial rahbari', True))
        self.assertTrue(head.check_password('0021') and head.must_change_password)
        self.assertEqual(User.objects.get(last_name='Toshev').role, 'teacher')
        kids = Student.objects.filter(group=group)
        self.assertEqual(kids.count(), 3)
        self.assertTrue(all(k.joined_on == bi.START for k in kids))
        a = kids.get(user__last_name='Sobirov')
        b = kids.get(user__last_name='Sobirova')
        self.assertEqual(list(a.parents.all()), list(b.parents.all()))                         # bitta telefon — bitta ota-ona
        self.assertEqual(report['parents_new'], 1)
        dec = Charge.objects.get(student=b, month=bi.START, group__isnull=True)
        self.assertEqual((dec.base_price, dec.discount_percent, dec.amount), (Decimal(695000), Decimal(10), Decimal(625500)))
        self.assertEqual(Charge.objects.get(student=a, month=bi.START, group__isnull=True).amount, Decimal(695000))   # to'liq oy
        self.assertEqual(StudentDiscount.objects.get(student__user__last_name='Rahimov').discount.percent, 30)
        again = bi.apply(self.data, commit=True)              # takror: telefoni bor bolalar qayta ochilmaydi
        self.assertEqual((again['groups_new'], again['kids_dup']), (0, 2))

    def test_new_staff_only_in_kindergarten_branch(self):
        """2026-12-06 xatosi: signal yangi xodimni asosiy filialga (maktab) ham qo'shardi. Yangi hisob — faqat bog'cha;
        maktabda allaqachon ishlayotgan (telefoni bor) xodim maktab filialini saqlaydi."""
        from unittest import mock
        school = Branch.objects.create(organization=Organization.objects.create(name='Sinov maktab', kind='school'), name='Asosiy')
        old = User.objects.create_user('eski', role='teacher', last_name='Karimova', first_name='Nodira', phone='90 000 00 22')
        old.branches.set([school])
        with mock.patch('org.models.default_branch', return_value=school):
            bi.apply(self.data, commit=True)
        head = User.objects.get(last_name='Aliyeva')
        self.assertEqual(list(head.branches.all()), [self.br])
        self.assertEqual(list(User.objects.get(last_name='Toshev').branches.all()), [self.br])
        self.assertEqual(list(User.objects.get(last_name='Olimova').branches.all()), [self.br])    # faqat guruh varag'idagi
        self.assertEqual(set(old.branches.all()), {school, self.br})
