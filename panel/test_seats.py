"""Ikki kursda o'qiydigan o'quvchi: 1 o'quvchi, 2 kurs o'rni; qo'shimcha kurs hisobi o'sha guruh filialiga (2026-12-06)."""
import datetime
from unittest import mock

from django.test import TestCase, override_settings
from django.urls import reverse

from academics.enrollment import seats_by_branch
from academics.models import Enrollment, Group
from accounts.models import Student, User
from billing.models import BillingSettings
from org.models import Branch, Organization
from panel.owner_stats import build_report

TODAY = datetime.date(2026, 12, 10)


@override_settings(PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])
class SeatsTests(TestCase):
    def setUp(self):
        p = mock.patch('django.utils.timezone.localdate', return_value=TODAY)
        p.start()
        self.addCleanup(p.stop)
        org = Organization.objects.create(name='Sinov markaz', kind='center')
        BillingSettings.objects.update_or_create(organization=org, defaults={'monthly_price': 300_000, 'billing_start': datetime.date(2026, 12, 1)})
        self.a = Branch.objects.create(organization=org, name='IELTS')
        self.b = Branch.objects.create(organization=org, name='Junior')
        ga = Group.objects.create(name='IELTS 1-3 T', branch=self.a, monthly_price=500_000)
        gb = Group.objects.create(name='Matematika 3-5 T', branch=self.b, monthly_price=200_000)
        for i in range(2):
            u = User.objects.create_user(f'k{i}', role='student', first_name='Ali', last_name=f'Valiyev{i}')
            s = Student.objects.create(user=u, group=ga, branch=self.a, joined_on=datetime.date(2026, 12, 1))
        Enrollment.objects.create(student=s, group=gb, joined_on=datetime.date(2026, 12, 1))
        self.boss = User.objects.create_user('boss', password='x', role='staff', is_superuser=True, is_staff=True)

    def test_seats_and_branch_attribution(self):
        self.assertEqual(dict(seats_by_branch(Student.objects.all())), {self.a.pk: 2, self.b.pk: 1})
        r = build_report(self.boss, TODAY, TODAY)
        rows = {row['branch'].name: row for o in r['orgs'] for row in o['rows']}
        self.assertEqual((rows['IELTS']['students'], rows['IELTS']['seats'], int(rows['IELTS']['expected'])), (2, 2, 1_000_000))
        self.assertEqual((rows['Junior']['students'], rows['Junior']['seats'], int(rows['Junior']['expected'])), (0, 1, 200_000))
        self.assertEqual((r['grand']['students'], r['grand']['seats']), (2, 3))

    def test_dashboard_shows_seats(self):
        self.client.force_login(self.boss)
        body = self.client.get(reverse('panel:dashboard') + '?kunlik=1').content.decode()
        self.assertIn("kurs o'rinlari: 3", body)
