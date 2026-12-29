"""Maktabda qo'shimcha guruh yo'q; to'lov oldidan tasdiqlash oynasi (2026-12-29). Ism-familiyalar — to'qima."""
from datetime import date
from unittest.mock import patch

from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from django.utils.html import escape

from academics.models import Enrollment, Group
from accounts.models import Student, User
from billing.models import BillingSettings, Payment
from org.models import Branch, Organization

TODAY = date(2026, 12, 15)


@override_settings(PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])
class Base(TestCase):
    kind = 'school'

    def setUp(self):
        p = patch('django.utils.timezone.localdate', return_value=TODAY)
        p.start()
        self.addCleanup(p.stop)
        org = Organization.objects.create(name='Sinov', kind=self.kind)
        BillingSettings.objects.update_or_create(organization=org, defaults={'monthly_price': 2_000_000, 'billing_start': date(2026, 12, 1)})
        br = Branch.objects.create(organization=org, name='Bino')
        self.g1 = Group.objects.create(name='5-A', branch=br)
        self.g2 = Group.objects.create(name='5-B', branch=br)
        u = User.objects.create_user('kid', role='student', first_name='Ali', last_name='Valiyev')
        self.s = Student.objects.create(user=u, group=self.g1, branch=br)
        self.client.force_login(User.objects.create_user('boss', password='x', role='staff', is_superuser=True, is_staff=True))
        self.card = reverse('panel:student', args=[self.s.pk])
        self.add = reverse('panel:enrollment_add', args=[self.s.pk])


class SchoolGroupTests(Base):
    def test_no_extra_group_in_school(self):
        self.assertNotContains(self.client.get(self.card), "Qo'shimcha guruhlar")
        r = self.client.post(self.add, {'group': self.g2.pk}, follow=True)
        self.assertContains(r, escape("Maktabda qo'shimcha guruh yo'q"))
        self.assertFalse(Enrollment.objects.exists())

    def test_old_open_one_can_still_be_closed(self):
        e = Enrollment.objects.create(student=self.s, group=self.g2)
        r = self.client.get(self.card)
        self.assertContains(r, reverse('panel:enrollment_leave', args=[self.s.pk, e.pk]))
        self.assertNotContains(r, self.add)
        self.client.post(reverse('panel:enrollment_leave', args=[self.s.pk, e.pk]))
        self.assertNotContains(self.client.get(self.card), "Qo'shimcha guruhlar")

    def test_pay_page_has_confirm(self):
        url = reverse('panel:pay', args=[self.s.pk])
        r = self.client.get(url)
        self.assertContains(r, 'data-debt="2000000"')
        self.assertContains(r, 'data-paid="0"')
        self.assertContains(r, 'Ha, qabul qilaman')
        Payment.objects.create(student=self.s, amount=500_000)
        Payment.objects.create(student=self.s, amount=70_000, voided=True)
        with patch('panel.views_finance.timezone.localdate', return_value=timezone.localtime().date()):
            self.assertEqual(self.client.get(url).context['today_paid'], 500_000)       # bekor qilingani sanalmaydi


class CenterGroupTests(Base):
    kind = 'center'

    def test_center_keeps_extra_groups(self):
        self.assertContains(self.client.get(self.card), self.add)
        self.client.post(self.add, {'group': self.g2.pk})
        self.assertTrue(Enrollment.objects.filter(student=self.s, group=self.g2, left_on=None).exists())
