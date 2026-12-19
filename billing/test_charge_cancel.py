"""Oylik hisobni qo'lda bekor qilish va tiklash (2026-12-19, founder: takroriy hisobni rahbar o'zi olib tashlasin). Ma'lumot — to'qima."""
import datetime

from django.test import TestCase, override_settings
from django.urls import reverse

from academics.models import Group
from accounts.models import Student, User
from billing.models import Charge, Payment
from billing.services import account, rebuild_charges
from org.models import Branch, Organization
from panel.models import AuditLog, Position, StaffProfile

DEC = datetime.date(2026, 12, 1)


@override_settings(PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])
class ChargeCancelTests(TestCase):
    def setUp(self):
        org = Organization.objects.create(name='Sinov markaz', kind='center')
        self.br = Branch.objects.create(organization=org, name='Markaz')
        other = Branch.objects.create(organization=org, name='Boshqa')
        g = Group.objects.create(branch=self.br, name='Beginner 12-14')
        u = User.objects.create_user('kid', role='student', first_name='Ali', last_name='Valiyev')
        self.s = Student.objects.create(user=u, branch=self.br, group=g, joined_on=datetime.date(2026, 11, 1))
        u2 = User.objects.create_user('kid2', role='student', first_name='Vali', last_name='Aliyev')
        self.s2 = Student.objects.create(user=u2, branch=other, joined_on=datetime.date(2026, 11, 1))
        pos = Position.objects.create(name='Sinov lavozim')

        def staff(name, perms):
            x = User.objects.create_user(name, password='x', role='staff')
            x.branches.set([self.br])
            StaffProfile.objects.create(user=x, position=pos, perms=perms)
            return x
        self.cashier = staff('kassir', ['students.view', 'payments.view', 'payments.accept'])
        self.head = staff('rahbar', ['students.view', 'payments.view', 'payments.accept', 'payments.charges'])
        self.main = Charge.objects.create(student=self.s, month=DEC, base_price=295_000, amount=209_000, days=22, month_days=31)
        self.dup = Charge.objects.create(student=self.s, group=g, month=DEC, base_price=295_000, amount=295_000)
        Payment.objects.create(student=self.s, amount=295_000, method='cash', for_month=DEC)

    def cancel(self, who, charge, reason='takroriy hisob'):
        self.client.force_login(who)
        r = self.client.post(reverse('panel:charge_cancel', args=[charge.pk]), {'reason': reason})
        charge.refresh_from_db()
        return r

    def test_head_cancels_and_restores(self):
        self.assertEqual(account(self.s)['debt'], 209_000)
        self.cancel(self.head, self.main)
        self.assertTrue(self.main.cancelled)
        self.assertTrue(self.main.cancel_reason.startswith("Qo'lda bekor qilindi"))
        self.assertEqual(account(self.s)['debt'], 0)
        self.assertTrue(AuditLog.objects.filter(verb='Oylik hisobni bekor qildi', target_id=self.s.pk).exists())
        rebuild_charges(self.s)                       # qayta hisoblash qo'lda bekor qilinganini tiklamaydi
        self.main.refresh_from_db()
        self.assertTrue(self.main.cancelled)
        body = self.client.get(reverse('panel:student', args=[self.s.pk])).content.decode()
        self.assertIn('Bekor qilingan hisoblar', body)
        self.assertIn(reverse('panel:charge_restore', args=[self.main.pk]), body)
        self.client.post(reverse('panel:charge_restore', args=[self.main.pk]))
        self.main.refresh_from_db()
        self.assertFalse(self.main.cancelled)
        self.assertEqual(account(self.s)['debt'], self.main.amount)      # kunlari qayta hisoblangan (11-oydan o'qiydi — to'liq oy)

    def test_reason_required(self):
        self.cancel(self.head, self.main, reason='  ')
        self.assertFalse(self.main.cancelled)

    def test_cashier_cannot(self):
        r = self.cancel(self.cashier, self.main)
        self.assertEqual(r.status_code, 403)
        self.assertFalse(self.main.cancelled)
        body = self.client.get(reverse('panel:student', args=[self.s.pk])).content.decode()
        self.assertNotIn(reverse('panel:charge_cancel', args=[self.main.pk]), body)

    def test_other_branch_student_404(self):
        c = Charge.objects.create(student=self.s2, month=DEC, base_price=295_000, amount=295_000)
        r = self.cancel(self.head, c)
        self.assertEqual(r.status_code, 404)
        self.assertFalse(c.cancelled)

    def test_auto_cancelled_not_restorable(self):
        Charge.objects.filter(pk=self.dup.pk).update(cancelled=True, cancel_reason="Chiqib ketgandan keyingi oy")
        self.client.force_login(self.head)
        self.client.post(reverse('panel:charge_restore', args=[self.dup.pk]))
        self.dup.refresh_from_db()
        self.assertTrue(self.dup.cancelled)
