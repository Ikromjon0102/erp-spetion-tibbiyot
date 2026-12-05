"""To'lov turini keyin tuzatish (2026-12-06): qabul qiluvchi — faqat o'sha kuni, rahbar (payments.void) — har doim. Ma'lumot — to'qima."""
import datetime

from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from accounts.models import Student, User
from billing.models import Payment
from org.models import Branch, Organization
from panel.models import AuditLog, Position, StaffProfile


@override_settings(PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])
class PaymentMethodTests(TestCase):
    def setUp(self):
        org = Organization.objects.create(name='Sinov maktab', kind='school')
        br = Branch.objects.create(organization=org, name='Asosiy')
        u = User.objects.create_user('kid', role='student', first_name='Ali', last_name='Valiyev')
        self.s = Student.objects.create(user=u, branch=br)
        pos = Position.objects.create(name='Kassir')

        def staff(name, perms):
            x = User.objects.create_user(name, password='x', role='staff')
            x.branches.set([br])
            StaffProfile.objects.create(user=x, position=pos, perms=perms)
            return x
        self.cashier = staff('kassir', ['students.view', 'payments.view', 'payments.accept'])
        self.head = staff('rahbar', ['students.view', 'payments.view', 'payments.accept', 'payments.void'])
        self.p = Payment.objects.create(student=self.s, amount=100_000, method='cash', received_by=self.cashier)

    def post(self, who, method):
        self.client.force_login(who)
        r = self.client.post(reverse('panel:payment_method', args=[self.p.pk]), {'method': method})
        self.p.refresh_from_db()
        return r

    def test_cashier_same_day(self):
        self.post(self.cashier, 'card')
        self.assertEqual(self.p.method, 'card')
        self.assertTrue(AuditLog.objects.filter(verb="To'lov turini o'zgartirdi").exists())
        body = self.client.get(reverse('panel:student', args=[self.s.pk])).content.decode()
        self.assertIn(reverse('panel:payment_method', args=[self.p.pk]), body)

    def test_cashier_next_day_refused_head_allowed(self):
        Payment.objects.filter(pk=self.p.pk).update(created_at=timezone.now() - datetime.timedelta(days=2))
        self.post(self.cashier, 'card')
        self.assertEqual(self.p.method, 'cash')
        body = self.client.get(reverse('panel:student', args=[self.s.pk])).content.decode()
        self.assertNotIn(reverse('panel:payment_method', args=[self.p.pk]), body)
        self.post(self.head, 'transfer')
        self.assertEqual(self.p.method, 'transfer')

    def test_voided_and_bad_method(self):
        self.post(self.cashier, 'bitcoin')
        self.assertEqual(self.p.method, 'cash')
        Payment.objects.filter(pk=self.p.pk).update(voided=True)
        self.post(self.head, 'card')
        self.assertEqual(self.p.method, 'cash')


class DailyIncomeTests(PaymentMethodTests):
    def test_daily_table_by_method(self):
        Payment.objects.create(student=self.s, amount=50_000, method='card', received_by=self.cashier)
        Payment.objects.create(student=self.s, amount=70_000, method='card', voided=True, received_by=self.cashier)
        from panel.views_finance import daily_income
        from billing.services import first_of_month
        d = daily_income(self.head, first_of_month(timezone.localdate()))
        self.assertEqual((d['total'], d['n'], d['totals'][:3]), (150_000, 2, [100_000, 0, 50_000]))
        self.client.force_login(self.head)
        body = self.client.get(reverse('panel:finance')).content.decode()
        self.assertIn("Kunlar bo'yicha tushum", body)
        self.assertIn('150 000', body)
