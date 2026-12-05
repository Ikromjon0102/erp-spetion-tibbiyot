"""O'quv markaz Excel bo'yicha yangilash (org/markaz_import.py). Ism va telefonlar — to'qima."""
import datetime
import tempfile
from decimal import Decimal
from pathlib import Path

from django.test import TestCase, override_settings
from openpyxl import Workbook

from academics.models import Course, Enrollment, Group, Level, Subject, Teaching
from accounts.models import Student, User
from billing.models import BillingSettings, Charge, Payment
from org import markaz_import as mi
from org.models import Branch, Organization
from panel.models import AuditLog

DEC = mi.START


def kid(last, first, group, phone=None, extra=()):
    u = User.objects.create_user(username=f'{last}-{first}-{User.objects.count()}'.lower(), role='student', first_name=first, last_name=last)
    s = Student.objects.create(user=u, group=group, branch=group.branch, joined_on=DEC)
    if phone:
        p = User.objects.filter(phone_digits=phone).first() or User.objects.create_user(
            username=phone, role='parent', phone=f'+{phone[:3]} {phone[3:5]} {phone[5:8]}-{phone[8:10]}-{phone[10:]}')
        s.parents.add(p)
    for g in extra:
        Enrollment.objects.create(student=s, group=g, joined_on=DEC)
    return s


def log(student, verb, label):
    AuditLog.objects.create(actor_name='Ustoz', verb=verb, target_type='student', target_id=student.pk, target_label=label)


@override_settings(PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])
class MarkazImportTests(TestCase):
    def setUp(self):
        self.org = Organization.objects.create(name='Sinov markaz', kind='center')
        BillingSettings.objects.update_or_create(organization=self.org, defaults={'monthly_price': 295_000, 'billing_start': DEC})
        br = {n: Branch.objects.create(organization=self.org, name=n) for n in ('IELTS zone', 'Junior', "Qo'g'ay", 'Markaz')}
        self.I, self.J, self.Q, self.M = br['IELTS zone'], br['Junior'], br["Qo'g'ay"], br['Markaz']
        eng = Course.objects.create(organization=self.org, name='Ingliz tili')
        self.ielts = Level.objects.create(course=eng, name='IELTS Standard', monthly_price=495_000)
        Level.objects.create(course=eng, name='Beginner', monthly_price=295_000)
        Level.objects.create(course=Course.objects.create(organization=self.org, name='Junior'), name='Junior', monthly_price=295_000)
        Level.objects.create(course=Course.objects.create(organization=self.org, name='Matematika'), name='Matematika', monthly_price=295_000)
        Level.objects.create(course=Course.objects.create(organization=self.org, name='SAT'), name='SAT', monthly_price=295_000)
        subj = Subject.objects.create(name='Ingliz tili')

        def teacher(last, first, phone, branch):
            u = User.objects.create_user(username=phone, role='teacher', first_name=first, last_name=last,
                                         phone=f'+{phone[:3]} {phone[3:5]} {phone[5:8]}-{phone[8:10]}-{phone[10:]}')
            u.branches.set([branch])
            return u
        self.asila = teacher('Jorayeva', 'Asila', '998900000001', self.I)
        self.bexruz = teacher('Abdullajanov', 'Bexruz', '998900000002', self.I)
        self.samandar = teacher('Abdullayev', 'Samandar', '998900000003', self.Q)
        self.nigora = teacher('Xabibova', 'Nigora', '998900000004', self.J)
        self.durdona = teacher('Maxmudova', 'Durdona', '998900000005', self.J)

        def group(name, branch, t, price=None):
            g = Group.objects.create(name=name, branch=branch, monthly_price=price)
            Teaching.objects.create(group=g, subject=subj, teacher=t)
            return g
        self.gI = group('IELTS 2-4 M (Asila)', self.I, self.asila, 495_000)
        self.gSAT = group('SAT 13-15 M (Bexruz)', self.I, self.bexruz, 499_000)
        self.gQ = group('IELTS 3-5 T (Samandar)', self.Q, self.samandar, 495_000)
        self.gJ = group('Junior 1 8-10 M new', self.J, self.nigora, 295_000)
        self.gM = group('Beginner 2-4 M (Durdona)', self.M, self.durdona, 295_000)

        self.s1 = kid('Valiyev', 'Aziz', self.gI, '998911000001')
        self.s2 = kid('Karimov', 'Bobur', self.gSAT, '998911000002')          # faylda yo'q -> chiqadi
        self.s3 = kid('Toshev', 'Ali', self.gSAT, '998911000003')             # faylda s2 ning ID si bilan yozilgan
        self.s4 = kid('Sobirova', 'Laylo', self.gQ, '998911000004')           # guruhi Qo'g'aydan IELTS zone'ga o'tadi
        self.s5 = kid('Rahimov', 'Jasur', self.gSAT, '998911000005')          # faylda yo'q, to'lovi bor -> qoladi
        self.s6 = kid('Nazarov', 'Umid', self.gM, '998911000006', extra=[self.gSAT])   # Markaz + SAT
        self.s7 = kid('Qodirova', 'Mohira', self.gI, '998911000007')          # ustoz chiqargan, faylda bor
        self.s8 = kid('Aliyev', 'Sardor', self.gJ, '998911000008')
        self.s9 = kid('Usmonov', 'Bek', self.gSAT, '998911000009')
        self.s9d = kid('Usmonov', 'Bek', self.gI, '998911000099')             # ustoz qayta qo'shgan takror
        Payment.objects.create(student=self.s5, amount=100_000)
        from billing.services import ensure_charges
        ensure_charges(list(Student.objects.values_list('pk', flat=True)))
        User.objects.update(date_joined=datetime.datetime(2026, 11, 30, 12, tzinfo=datetime.timezone.utc))   # namunadan oldin
        self.s7.leave()
        log(self.s7, "O'quvchini guruhdan chiqardi (ustoz)", 'Mohira Qodirova ← IELTS 2-4 M (Asila)')
        log(self.s9d, "O'quvchi qo'shdi (ustoz)", 'Bek Usmonov → IELTS 2-4 M (Asila)')

        tmp = Path(tempfile.mkdtemp())
        self.ielts_path, self.junior_path = tmp / 'ielts.xlsx', tmp / 'junior.xlsx'
        self.template()
        self.junior()

    def template(self):
        wb = Workbook()
        u = wb.active
        u.title = 'Ustozlar'
        g, s = wb.create_sheet('Guruhlar'), wb.create_sheet("O'quvchilar")
        for ws in (u, g, s):
            ws.append(['sarlavha'])
            ws.append(['namuna'])
        u.append([1, 'Jorayeva', 'Asila', '90 000 00 01', 'IELTS zone', 'Ingliz tili', '', 'Jorayeva Asila', self.asila.pk])
        u.append([2, 'Abdullayev', 'Samandar', '90 000 00 03', 'IELTS zone', 'Ingliz tili', '', 'Abdullayev Samandar', self.samandar.pk])
        g.append([1, 'IELTS zone', 'IELTS 2-4 M (Asila)', 'Ingliz tili', 'Jorayeva Asila', None, 'Toq kunlar (Du, Chor, Ju)', None,
                  datetime.time(14), datetime.time(16), '1-xona', 495000, None, None, None, self.gI.pk])
        g.append([2, 'IELTS zone', "IELTS 3-5 T Qo'g'ay (Samandar)", 'Ingliz tili', 'Abdullayev Samandar', None,
                  'Juft kunlar (Se, Pay, Sha)', None, datetime.time(15), datetime.time(16, 30), '5-xona', 495000, None, None, None,
                  self.gSAT.pk])                                                    # eski qator ustiga yozilgan
        dec = datetime.datetime(2026, 12, 1)
        s.append([1, 'Valiyev', 'Aziz', None, 'IELTS 2-4 M (Asila)', None, None, '91 100 00 01', None, dec, 100, 'asoschi biladi',
                  None, None, self.s1.pk])
        s.append([2, 'Toshev', 'Ali', None, 'IELTS 2-4 M (Asila)', None, None, '91 100 00 03', None, dec, 1, 'asoschi biladi',
                  None, None, self.s2.pk])                                          # s2 ning ID si — boshqa bola
        s.append([3, 'Sobirova', 'Laylo', None, "IELTS 3-5 T Qo'g'ay (Samandar)", None, None, '91 100 00 04', None, dec, None, None,
                  None, None, self.s9.pk])
        s.append([4, 'Qodirova', 'Mohira', None, 'IELTS 2-4 M (Asila)', None, None, '91 100 00 07', None, dec, None, None, None,
                  None, self.s7.pk])
        s.append([5, 'Usmonov', 'Bek', None, 'IELTS 2-4 M (Asila)', None, None, '91 100 00 09', None, dec, None, None, None,
                  None, None])
        s.append([6, 'Yangiyev', 'Olim', None, 'IELTS 2-4 M (Asila)', None, 'Yangiyev Karim', '91 100 00 10', None, dec, None, None,
                  None, None, None])
        wb.save(self.ielts_path)

    def junior(self):
        wb = Workbook()
        a = wb.active
        a.title = 'Junior 1 Mondays'
        a.append(['SPETION JUNIOR - Junior 1 (Mondays)'])
        a.append(['Active students'])
        a.append(['Name', 'Phone number', 'Parents', 'Phone number'])
        a.append(['Nigora 8-10 M '])
        a.append(['Sardor Aliyev ', 911000008])
        b = wb.create_sheet('Matematika Mondays')
        b.append(['SPETION JUNIOR - Matematika (Mondays)'])
        b.append(['Active students'])
        b.append(['Name', 'Phone number', 'Parents', 'Phone number'])
        b.append(['Durdona 10-12M'])
        b.append(['Sardor Aliyev', 911000008])
        b.append(['Madina Karimova', None, 'Karimov Anvar', 911000011])
        wb.save(self.junior_path)

    def files(self):
        return [mi.parse_template(self.ielts_path), mi.parse_junior(self.junior_path)]

    def test_parse(self):
        t, j = self.files()
        self.assertEqual((t['branch'], len(t['groups']), len(t['students'])), ('IELTS zone', 2, 6))
        self.assertEqual((t['groups'][0]['days'], t['groups'][0]['start'], t['groups'][0]['minutes']), ('024', '14:00', 120))
        self.assertEqual([g['name'] for g in j['groups']], ['Junior 1 8-10 M (Nigora)', 'Matematika 10-12 M (Durdona)'])
        sardor = next(s for s in j['students'] if s['first'] == 'Sardor')
        self.assertEqual((sardor['last'], sardor['extra']), ('Aliyev', ['Matematika 10-12 M (Durdona)']))   # ikki varaq — bitta bola
        self.assertEqual(mi.time_from_name('Matematika M (08-10)'), ('08:00', 120))
        self.assertEqual(mi.time_from_name('IELTS 1-3 T'), ('13:00', 120))
        self.assertEqual(mi.level_of('Beginner Junior 8-10 M'), ('Ingliz tili', 'Beginner'))
        self.assertEqual(mi.level_of('Pre-Intermediate 1-3 T'), ('Ingliz tili', 'Pre-Intermediate'))

    def test_dry_run_writes_nothing(self):
        report = mi.apply(self.files(), commit=False)
        self.assertGreater(report['counts']['absent_left'], 0)
        self.s2.refresh_from_db()
        self.assertFalse(self.s2.has_left)
        self.assertFalse(Student.objects.filter(user__last_name='Yangiyev').exists())

    def test_commit(self):
        r = mi.apply(self.files(), commit=True)
        for s in (self.s1, self.s2, self.s3, self.s4, self.s5, self.s6, self.s7, self.s8, self.s9, self.s9d):
            s.refresh_from_db()
            s.user.refresh_from_db()
        self.gI.refresh_from_db()
        self.assertEqual((self.gI.level, self.gI.monthly_price, self.gI.weekdays, self.gI.room), (self.ielts, None, '024', '1'))   # «1-xona» → xonalar ro'yxatida «1»
        # 1) ID ishonchli faqat ism mos kelsa
        self.assertTrue(any('Toshev Ali' in x for x in r['id_reused']))
        self.assertEqual(self.s3.group, self.gI)
        self.assertTrue(self.s2.has_left)                                           # faylda yo'q
        self.assertTrue(Charge.objects.get(student=self.s2, month=DEC, group__isnull=True).cancelled)
        # 4) guruh Qo'g'aydan IELTS zone'ga, o'quvchisi ham
        self.gQ.refresh_from_db()
        self.assertEqual((self.gQ.name, self.gQ.branch), ("IELTS 3-5 T Qo'g'ay (Samandar)", self.I))
        self.assertEqual((self.s4.group, self.s4.branch), (self.gQ, self.I))
        # 2) to'lovi bor — tegilmaydi; Markazdagi guruhi saqlanadi
        self.assertFalse(self.s5.has_left)
        self.assertEqual((self.s6.group, self.s6.has_left), (self.gM, False))
        self.assertFalse(Enrollment.objects.filter(student=self.s6, group=self.gSAT, left_on__isnull=True).exists())
        # 3) ustoz chiqargani chiqqanicha; ustoz qayta qo'shgan takror yopiladi
        self.assertTrue(self.s7.has_left)
        self.assertEqual(self.s9.group, self.gI)
        self.assertTrue(self.s9d.has_left)
        # 6) chegirma: 100% yoziladi, 1% — yo'q
        self.assertEqual(Charge.objects.get(student=self.s1, month=DEC, group__isnull=True).amount, Decimal(0))
        self.assertTrue(any('Toshev Ali: 1%' in x for x in r['discount_skipped']))
        # yangi o'quvchi
        new = Student.objects.get(user__last_name='Yangiyev')
        self.assertEqual((new.group, new.joined_on), (self.gI, DEC))
        # 7) Junior: ustoz + vaqt bo'yicha mavjud guruh, nomi va jadvali; matematika — qo'shimcha guruh
        self.gJ.refresh_from_db()
        self.assertEqual((self.gJ.name, self.gJ.weekdays, self.gJ.start_time), ('Junior 1 8-10 M (Nigora)', '024', datetime.time(8)))
        self.assertEqual(self.gJ.level.name, 'Junior')
        math = Group.objects.get(name='Matematika 10-12 M (Durdona)')
        self.assertEqual((math.branch, math.level.name), (self.J, 'Matematika'))
        self.assertTrue(Enrollment.objects.filter(student=self.s8, group=math, left_on__isnull=True).exists())
        self.assertEqual(Teaching.objects.get(group=math).teacher, self.durdona)
        # SAT guruhida to'lovli o'quvchi qolgan — o'chirilmaydi
        self.assertTrue(Group.objects.filter(pk=self.gSAT.pk).exists())
        again = mi.apply(self.files(), commit=True)                               # takror — yangi narsa ochilmaydi
        self.assertEqual(again['counts'].get('students_new', 0) + again['counts'].get('groups_new', 0), 0)
