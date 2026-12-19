"""Qo'shimcha guruh asosiy qilinganda takroriy hisob qolmasligi (2026-12-19). Ma'lumot — to'qima."""
import datetime

from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from academics.enrollment import absorb_main
from academics.models import Enrollment, Group
from accounts.models import Student, User
from billing.models import Charge
from billing.services import DUP_MAIN_REASON, first_of_month, is_manual_cancel
from journal import roster
from org.models import Branch, Organization
from panel.models import Position, StaffProfile


@override_settings(PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])
class AbsorbMainTests(TestCase):
    def setUp(self):
        self.month = first_of_month(timezone.localdate())
        org = Organization.objects.create(name='Sinov markaz', kind='center')
        self.br = Branch.objects.create(organization=org, name='Markaz')
        self.g1 = Group.objects.create(branch=self.br, name='Kids 1', monthly_price=209_000)
        self.g2 = Group.objects.create(branch=self.br, name='Kids 2', monthly_price=295_000)
        u = User.objects.create_user('kid', role='student', first_name='Ali', last_name='Valiyev')
        joined = (self.month - datetime.timedelta(days=40)).replace(day=1)
        self.s = Student.objects.create(user=u, branch=self.br, group=self.g1, joined_on=joined)
        Enrollment.objects.create(student=self.s, group=self.g2, joined_on=joined)
        days = (first_of_month(self.month + datetime.timedelta(days=32)) - self.month).days
        self.main = Charge.objects.create(student=self.s, month=self.month, base_price=209_000, amount=209_000,
                                          days=days, month_days=days)
        self.extra = Charge.objects.create(student=self.s, group=self.g2, month=self.month, base_price=295_000, amount=295_000,
                                           days=days, month_days=days)

    def active_now(self):
        return list(self.s.charges.filter(month=self.month, cancelled=False))

    def test_edit_main_to_enrolled_group(self):
        head = User.objects.create_user('rahbar', password='x', role='staff')
        head.branches.set([self.br])
        StaffProfile.objects.create(user=head, position=Position.objects.create(name='Sinov lavozim'),
                                    perms=['students.view', 'students.change', 'students.move'])
        self.client.force_login(head)
        self.client.post(reverse('panel:student_edit', args=[self.s.pk]),
                         {'last_name': 'Valiyev', 'first_name': 'Ali', 'group': self.g2.pk})
        self.s.refresh_from_db()
        self.assertEqual(self.s.group, self.g2)
        active = self.active_now()
        self.assertEqual(len(active), 1)                         # shu oy bitta hisob — yangi guruh narxida
        self.assertEqual(active[0].pk, self.main.pk)
        self.assertEqual(active[0].base_price, 295_000)
        self.extra.refresh_from_db()
        self.assertTrue(self.extra.cancelled)
        self.assertEqual(self.extra.cancel_reason, DUP_MAIN_REASON)
        self.assertTrue(is_manual_cancel(self.extra))            # rahbar «Bekor qilingan hisoblar»da ko'radi va tiklay oladi
        self.assertFalse(self.s.enrollments.filter(group=self.g2, left_on__isnull=True).exists())

    def test_no_main_charge_keeps_extra(self):
        self.main.delete()
        Student.objects.filter(pk=self.s.pk).update(group=self.g2)
        self.s.refresh_from_db()
        self.assertEqual(absorb_main(self.s), 0)                 # asosiy hisob yo'q — o'quvchi hisobsiz qolmaydi
        self.extra.refresh_from_db()
        self.assertFalse(self.extra.cancelled)

    def test_past_months_untouched(self):
        prev = first_of_month(self.month - datetime.timedelta(days=1))
        old = Charge.objects.create(student=self.s, group=self.g2, month=prev, base_price=295_000, amount=295_000)
        Charge.objects.create(student=self.s, month=prev, base_price=209_000, amount=209_000)
        Student.objects.filter(pk=self.s.pk).update(group=self.g2)
        self.s.refresh_from_db()
        absorb_main(self.s)
        old.refresh_from_db()
        self.assertFalse(old.cancelled)                          # o'tgan oy — ikkala guruhda o'qigan, tegilmaydi

    def test_roster_enroll_into_main_group_ignored(self):
        roster.enroll(self.s, self.g1)
        self.assertFalse(Enrollment.objects.filter(student=self.s, group=self.g1).exists())
