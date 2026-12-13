"""Har filialning o'z kassasi (founder 2026-12-13): ikki filialda o'qiydigan o'quvchi to'lovi o'sha filial guruhi hisobini yopadi."""
from datetime import date
from unittest.mock import patch

from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse

from academics.models import Course, Enrollment, Group, Level
from academics.test_levels import staff, student
from accounts.models import Student
from billing.models import BillingSettings, Payment
from billing.services import account, allocate_by_branch, ensure_charges, summaries
from org.models import Branch, Organization
from org.scope import scope_payments, scope_students

TODAY = date(2026, 12, 15)
DEC = date(2026, 12, 1)


@override_settings(PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])
class BranchKassaTests(TestCase):
    def setUp(self):
        cache.clear()
        p = patch('django.utils.timezone.localdate', return_value=TODAY)
        p.start()
        self.addCleanup(p.stop)
        org = Organization.objects.create(name='Markaz', kind='center')
        self.a = Branch.objects.create(organization=org, name='Filial A')
        self.b = Branch.objects.create(organization=org, name='Filial B')
        BillingSettings.objects.update_or_create(organization=org, defaults={'monthly_price': 100_000, 'billing_start': DEC})
        course = Course.objects.create(organization=org, name='Ingliz', order=1)
        la = Level.objects.create(course=course, name='A1', order=1, monthly_price=300_000)
        lb = Level.objects.create(course=Course.objects.create(organization=org, name='Matematika', order=2), name='M1', order=1,
                                  monthly_price=200_000)
        self.ga = Group.objects.create(name='Ingliz A', branch=self.a, level=la)
        self.gb = Group.objects.create(name='Matem B', branch=self.b, level=lb)
        self.s = student('Ali', self.ga, self.a)
        Enrollment.objects.create(student=self.s, group=self.gb)
        ensure_charges([self.s.pk], TODAY)
        self.kassa_a = staff('kassa_a', 'Reception', [self.a])
        self.kassa_b = staff('kassa_b', 'Reception', [self.b])

    def test_payment_closes_only_its_branch(self):
        Payment.objects.create(student=self.s, amount=500_000, branch=self.a)
        bill = account(self.s)
        by = {r['branch_id']: r for r in bill['rows']}
        self.assertEqual((by[self.a.pk]['debt'], by[self.b.pk]['debt']), (0, 200_000))   # A to'lovi B qarzini yopmaydi
        self.assertEqual(bill['advance_by_branch'], {self.a.pk: 200_000})
        self.assertEqual((summaries([self.s.pk])[self.s.pk]['debt'], summaries([self.s.pk])[self.s.pk]['advance']), (200_000, 200_000))

    def test_old_payment_defaults_to_student_branch(self):
        p = Payment.objects.create(student=self.s, amount=1)
        self.assertEqual(p.branch_id, self.a.pk)

    def test_payment_in_branch_without_charges_goes_to_own(self):
        c = Branch.objects.create(organization=self.a.organization, name='Filial C')     # o'quvchi ilgari shu yerda bo'lgan
        _, adv = allocate_by_branch([(DEC, 300, self.a.pk)], [(300, None, c.pk)], own=self.a.pk)
        self.assertEqual(adv, {})

    def test_other_branch_cashier_takes_own_group_payment(self):
        self.assertIn(self.s, scope_students(Student.objects.all(), self.kassa_b))         # B kassiri o'quvchini ko'radi
        self.client.force_login(self.kassa_b)
        url = reverse('panel:pay', args=[self.s.pk])
        page = self.client.get(url)
        self.assertEqual(page.context['kassa'], self.b)
        self.assertEqual(page.context['bill']['debt'], 200_000)                            # faqat B guruhi qarzi
        r = self.client.post(url, {'filial': self.a.pk, 'amount': 200_000, 'method': 'cash', 'paid_on': '2026-12-15',
                                   'for_month': '2026-12-01'})
        self.assertEqual(r.status_code, 302)
        p = Payment.objects.get()
        self.assertEqual(p.branch, self.b)                                                 # A tanlansa ham — o'z kassasi
        self.assertEqual(self.client.get(r['Location']).status_code, 200)                  # chekni ochadi
        self.assertEqual(list(scope_payments(Payment.objects.all(), self.kassa_a)), [])    # A kassasida ko'rinmaydi
        self.assertEqual(account(self.s)['debt'], 300_000)

    def test_own_cashier_sees_own_kassa(self):
        self.client.force_login(self.kassa_a)
        page = self.client.get(reverse('panel:pay', args=[self.s.pk]))
        self.assertEqual(page.context['kassa'], self.a)
        self.assertEqual(page.context['bill']['debt'], 300_000)
        self.assertContains(page, 'bir nechta filialda')

    def test_debt_not_doubled_across_branches(self):
        """Ali: A filialda 300 000, B filialda 200 000 — har filial o'z qismini ko'radi, founder jami bir marta."""
        from accounts.models import User
        from panel.owner_stats import build_report
        for user, want in ((self.kassa_a, 300_000), (self.kassa_b, 200_000)):
            self.client.force_login(user)
            r = self.client.get(reverse('panel:debtors'))
            self.assertEqual(r.context['debt_total'], want)
        owner = User.objects.create_superuser(username='egasi', password='x')
        self.client.force_login(owner)
        self.assertEqual(self.client.get(reverse('panel:debtors')).context['debt_total'], 500_000)
        rows = {r['branch'].pk: r['debt'] for o in build_report(owner, TODAY, TODAY)['orgs'] for r in o['rows']}
        self.assertEqual((rows[self.a.pk], rows[self.b.pk]), (300_000, 200_000))
