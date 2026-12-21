"""Kassa qoldig'i va pulni ko'chirish (2026-12-21): boshlang'ich qoldiq, ko'chirish, qo'lda topshirish, filiallararo,
bekor qilish, ruxsat va filial ajratilishi. Ma'lumot — to'qima."""
import datetime

from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts.models import Student, User
from billing.models import Payment
from finance.cashbox import branch_balances
from finance.models import CashMove, Expense, ExpenseCategory
from org.models import Branch, Organization
from panel.models import AuditLog, Position, StaffProfile


def cell(branch, key):
    return next(c['value'] for c in branch_balances(branch)['cells'] if c['key'] == key)


@override_settings(PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])
class CashMoveTests(TestCase):
    def setUp(self):
        org = Organization.objects.create(name='Sinov markaz', kind='center')
        self.a = Branch.objects.create(organization=org, name='Filial A')
        self.b = Branch.objects.create(organization=org, name='Filial B')
        pos = Position.objects.create(name='Admin')

        def staff(name, perms, branches):
            x = User.objects.create_user(name, password='x', role='staff', first_name=name.title())
            x.branches.set(branches)
            StaffProfile.objects.create(user=x, position=pos, perms=perms)
            return x
        self.cashier = staff('kassir', ['payments.view', 'payments.accept', 'payments.cashbox'], [self.a])
        self.viewer = staff('korvchi', ['payments.view'], [self.a])
        self.head = staff('rahbar', ['payments.view', 'payments.void', 'payments.cashbox', 'expenses.view'], [self.a])
        self.cashier_b = staff('kassirb', ['payments.view', 'payments.cashbox'], [self.b])
        self.today = timezone.localdate()
        self.yesterday = self.today - datetime.timedelta(days=1)
        u = User.objects.create_user('ali', role='student', first_name='Ali')
        self.kid = Student.objects.create(user=u, branch=self.a)

    def login(self, who):
        self.client.force_login(who)

    def opening(self, branch=None, day=None, **amounts):
        self.login(self.cashier if (branch or self.a) == self.a else self.cashier_b)
        data = {'branch': (branch or self.a).pk, 'date': str(day or self.yesterday), 'note': ''}
        data.update({f'm_{k}': v for k, v in amounts.items()})
        return self.client.post(reverse('panel:cash_opening'), data)

    def move(self, who=None, **data):
        self.login(who or self.cashier)
        base = {'kind': 'move', 'branch': self.a.pk, 'date': str(self.today), 'from_method': 'cash', 'amount': '100 000',
                'to_method': 'transfer', 'to_branch': '', 'handed_to': '', 'note': ''}
        base.update(data)
        return self.client.post(reverse('panel:cash_move_add'), base)

    def test_balance_formula(self):
        self.assertIsNone(cell(self.a, 'cash'))                                   # boshlang'ich qoldiq yo'q — noma'lum
        r = self.opening(cash='1 000 000', transfer='0')
        self.assertEqual(r.status_code, 302)
        self.assertEqual(CashMove.objects.filter(kind='opening').count(), 2)      # bo'sh qoldirilgan turlar yozilmaydi
        # boshlang'ichdan oldingi to'lov sanalmaydi, keyingisi sanaladi; bekor qilingani sanalmaydi
        Payment.objects.create(student=self.kid, amount=50_000, method='cash', paid_on=self.yesterday - datetime.timedelta(days=1))
        Payment.objects.create(student=self.kid, amount=300_000, method='cash', paid_on=self.yesterday)
        Payment.objects.create(student=self.kid, amount=999_000, method='cash', voided=True)
        Expense.objects.create(branch=self.a, category=ExpenseCategory.objects.create(name='Kanselyariya'), amount=40_000, method='cash')
        self.assertEqual(cell(self.a, 'cash'), 1_260_000)
        self.assertEqual(self.move(amount='500 000').status_code, 302)           # naqd → bank
        self.assertEqual(self.move(kind='handover', amount='200 000', handed_to='Founder').status_code, 302)
        self.assertEqual(cell(self.a, 'cash'), 560_000)
        self.assertEqual(cell(self.a, 'transfer'), 500_000)
        self.assertIsNone(cell(self.a, 'card'))
        self.assertEqual(branch_balances(self.a)['total'], 1_060_000)
        self.assertTrue(AuditLog.objects.filter(verb="Kassadan pulni qo'lda topshirdi").exists())

    def test_move_to_other_branch(self):
        self.opening(cash='1 000 000')
        self.opening(branch=self.b, cash='0')
        self.assertEqual(self.move(amount='300 000', to_method='cash', to_branch=self.b.pk).status_code, 302)
        self.assertEqual((cell(self.a, 'cash'), cell(self.b, 'cash')), (700_000, 300_000))
        # qabul qilgan filial kassiri ham ro'yxatda ko'radi
        self.login(self.cashier_b)
        c = self.client.get(reverse('panel:cashbox')).context
        self.assertEqual([r['kind'] for r in c['page']], ['move'])
        self.assertEqual(c['page'][0]['who'], 'Filial A → Filial B (naqd)')
        self.assertEqual(c['income'], 0)                                           # ko'chirish kirim emas

    def test_validation(self):
        r = self.move(to_method='cash')                                            # shu filial, bir xil tur
        self.assertEqual(r.status_code, 200)
        self.assertIn('to_method', r.context['form'].errors)
        r = self.move(kind='handover', handed_to=' ')
        self.assertIn('handed_to', r.context['form'].errors)
        r = self.move(date=str(self.today + datetime.timedelta(days=1)))
        self.assertIn('date', r.context['form'].errors)
        r = self.move(branch=self.b.pk)                                            # boshqa filial kassasidan yozolmaydi
        self.assertIn('branch', r.context['form'].errors)
        self.login(self.cashier)
        r = self.client.post(reverse('panel:cash_opening'), {'branch': self.a.pk, 'date': str(self.today)})
        self.assertEqual(r.status_code, 200)
        self.assertFalse(CashMove.objects.exists())

    def test_permissions(self):
        self.login(self.viewer)
        self.assertNotEqual(self.client.get(reverse('panel:cash_move_add')).status_code, 200)
        self.assertNotEqual(self.client.get(reverse('panel:cash_opening')).status_code, 200)
        self.opening(cash='1 000 000')
        self.login(self.viewer)                                                    # ko'radi (qoldiq ham), lekin yozolmaydi
        c = self.client.get(reverse('panel:cashbox')).context
        self.assertEqual(c['balances'][0]['total'], 1_000_000)
        self.assertFalse(c['can_cashbox'])

    def test_void(self):
        self.opening(cash='1 000 000')
        self.move(amount='400 000')
        m = CashMove.objects.get(kind='move')
        url = reverse('panel:cash_move_void', args=[m.pk])
        self.login(self.viewer)
        self.client.post(url, {'reason': 'xato'})
        m.refresh_from_db()
        self.assertFalse(m.voided)                                                 # yozmagan, ruxsatsiz
        self.login(self.cashier)
        self.client.post(url, {'reason': ''})
        m.refresh_from_db()
        self.assertFalse(m.voided)                                                 # sababsiz
        self.client.post(url, {'reason': 'summa xato'})
        m.refresh_from_db()
        self.assertTrue(m.voided)
        self.assertEqual(cell(self.a, 'cash'), 1_000_000)
        # kecha yozilgan — kassir bekor qilolmaydi, rahbar (payments.void) qiladi
        old = CashMove.objects.create(kind='move', branch=self.a, date=self.yesterday, amount=10_000, from_method='cash',
                                      to_method='card', created_by=self.cashier)
        CashMove.objects.filter(pk=old.pk).update(created_at=timezone.now() - datetime.timedelta(days=1))
        url = reverse('panel:cash_move_void', args=[old.pk])
        self.client.post(url, {'reason': 'x'})
        self.assertFalse(CashMove.objects.get(pk=old.pk).voided)
        self.login(self.head)
        self.client.post(url, {'reason': 'x'})
        self.assertTrue(CashMove.objects.get(pk=old.pk).voided)

    def test_other_branch_cannot_see(self):
        self.opening(cash='1 000 000')
        self.move(amount='100 000')
        m = CashMove.objects.get(kind='move')
        self.login(self.cashier_b)
        c = self.client.get(reverse('panel:cashbox')).context
        self.assertEqual(c['count'], 0)
        self.assertEqual([b['branch'] for b in c['balances']], [self.b])
        r = self.client.post(reverse('panel:cash_move_void', args=[m.pk]), {'reason': 'x'})
        self.assertEqual(r.status_code, 404)

    def test_cashbox_list_and_filter(self):
        self.opening(cash='1 000 000')
        self.move(amount='100 000', to_method='card')
        self.login(self.head)
        c = self.client.get(reverse('panel:cashbox'), {'tur': 'move', 'dan': str(self.yesterday)}).context
        self.assertEqual(sorted(r['move_kind'] for r in c['page']), ['move', 'opening'])
        self.assertEqual(self.client.get(reverse('panel:cashbox'), {'usul': 'card'}).context['count'], 1)   # kelgan tur bo'yicha ham
        body = self.client.get(reverse('panel:cashbox')).content.decode()
        self.assertIn('Naqd → Plastik karta', body)
        self.assertIn('Kassadagi qoldiq', body)
