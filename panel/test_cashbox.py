"""Kassa sahifasi (2026-12-06): kirim + chiqim bitta ro'yxatda, to'lov turi plitkalari, filtrlar, ruxsat va filial ajratilishi.
Ma'lumot — to'qima."""
import datetime

from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts.models import Student, User
from billing.models import Payment
from finance.models import Expense, ExpenseCategory
from org.models import Branch, Organization
from panel.models import Position, StaffProfile


@override_settings(PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])
class CashboxTests(TestCase):
    def setUp(self):
        org = Organization.objects.create(name='Sinov markaz', kind='center')
        self.br = Branch.objects.create(organization=org, name='Filial A')
        self.other = Branch.objects.create(organization=org, name='Filial B')
        pos = Position.objects.create(name='Admin')

        def staff(name, perms, branches):
            x = User.objects.create_user(name, password='x', role='staff', first_name=name.title())
            x.branches.set(branches)
            StaffProfile.objects.create(user=x, position=pos, perms=perms)
            return x
        self.cashier = staff('kassir', ['payments.view', 'payments.accept'], [self.br])
        self.head = staff('rahbar', ['payments.view', 'payments.reports', 'expenses.view', 'expenses.add'], [self.br])

        def kid(name, br):
            u = User.objects.create_user(name, role='student', first_name=name.title(), last_name='Testov')
            return Student.objects.create(user=u, branch=br)
        self.s1, self.s2, self.far = kid('ali', self.br), kid('vali', self.br), kid('uzoq', self.other)
        self.today = timezone.localdate()
        Payment.objects.create(student=self.s1, amount=300_000, method='cash', received_by=self.cashier)
        Payment.objects.create(student=self.s2, amount=200_000, method='card', received_by=self.head)
        Payment.objects.create(student=self.s2, amount=999_000, method='cash', received_by=self.cashier, voided=True, void_reason='xato')
        Payment.objects.create(student=self.far, amount=777_000, method='cash')                       # boshqa filial
        Payment.objects.create(student=self.s1, amount=50_000, method='terminal', paid_on=self.today - datetime.timedelta(days=3))
        cat = ExpenseCategory.objects.create(name='Kanselyariya')
        Expense.objects.create(branch=self.br, category=cat, amount=40_000, payee='Do\'kon', method='cash', created_by=self.head)
        Expense.objects.create(branch=self.other, category=cat, amount=11_000, method='cash')

    def get(self, who, **params):
        self.client.force_login(who)
        return self.client.get(reverse('panel:cashbox'), params)

    def test_head_sees_income_and_expense_today(self):
        r = self.get(self.head)
        self.assertEqual(r.status_code, 200)
        c = r.context
        self.assertEqual((c['income'], c['spent'], c['net']), (500_000, 40_000, 460_000))   # bekor va boshqa filial sanalmaydi
        self.assertEqual(c['count'], 4)                                                       # 3 to'lov (1 bekor) + 1 xarajat
        cash = next(t for t in c['tiles'] if t['key'] == 'cash')
        self.assertEqual((cash['in'], cash['out'], cash['net']), (300_000, 40_000, 260_000))
        body = r.content.decode()
        self.assertIn('Kanselyariya', body)
        self.assertNotIn('Uzoq', body)

    def test_cashier_without_expense_perm_sees_only_income(self):
        c = self.get(self.cashier).context
        self.assertFalse(c['show_out'])
        self.assertEqual((c['income'], c['spent'], c['count']), (500_000, 0, 3))

    def test_filters_and_period(self):
        c = self.get(self.head, usul='cash').context
        self.assertEqual((c['income'], c['spent']), (300_000, 40_000))
        self.assertEqual(next(t for t in c['tiles'] if t['key'] == 'card')['in'], 200_000)   # plitkalar filtrsiz qoladi
        self.assertEqual(self.get(self.head, tur='out').context['income'], 0)
        self.assertEqual(self.get(self.head, xodim=str(self.head.pk)).context['count'], 2)
        self.assertEqual(self.get(self.head, q='vali').context['count'], 2)
        week = self.get(self.head, dan=str(self.today - datetime.timedelta(days=7)), gacha=str(self.today)).context
        self.assertEqual(week['income'], 550_000)
        only_from = self.get(self.head, dan=str(self.today - datetime.timedelta(days=7))).context   # «gacha» bo'sh — bugungacha
        self.assertEqual((only_from['d2'], only_from['income']), (self.today, 550_000))

    def test_excel_needs_reports_perm(self):
        r = self.get(self.head, excel='1')
        self.assertEqual(r['Content-Type'][:30], 'application/vnd.openxmlformats')
        r = self.get(self.cashier, excel='1')
        self.assertEqual(r.status_code, 200)
        self.assertIn('text/html', r['Content-Type'])

    def test_no_permission(self):
        nobody = User.objects.create_user('x', password='x', role='staff')
        StaffProfile.objects.create(user=nobody, position=Position.objects.first(), perms=[])
        self.client.force_login(nobody)
        self.assertNotEqual(self.client.get(reverse('panel:cashbox')).status_code, 200)
