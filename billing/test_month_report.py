"""«Oylik kutilayotgan tushum» hisoboti: chegirma / grant / chala oy bo'yicha filtr va jamlar."""
from datetime import date
from decimal import Decimal

from django.test import TestCase, override_settings

from academics.models import Group
from accounts.models import Student, User
from panel.models import Position, StaffProfile

from . import reports
from .models import BillingSettings, Discount, StudentDiscount

FAST = override_settings(PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])
DEC10 = date(2026, 12, 10)


def kid(username, last, group, joined=date(2026, 9, 1)):
    u = User.objects.create_user(username=username, password='x', role='student', first_name='Ali', last_name=last)
    return Student.objects.create(user=u, group=group, joined_on=joined)


@FAST
class MonthReportTests(TestCase):
    def setUp(self):
        BillingSettings.objects.update_or_create(pk=1, defaults={'monthly_price': 1000000, 'due_day': 10, 'billing_start': date(2026, 12, 1)})
        self.g = Group.objects.create(name='5-A', year='2026')
        self.ten = Discount.objects.create(name='Aka-uka', percent=10)
        self.grant = Discount.objects.create(name='Grant', percent=100)
        self.plain = kid('a', 'Avazov', self.g)
        self.sib = kid('b', 'Bakirov', self.g)
        self.top = kid('c', 'Valiyev', self.g)
        self.new = kid('d', 'Davronov', self.g, joined=date(2026, 12, 21))         # 11/31 kun
        StudentDiscount.objects.create(student=self.sib, discount=self.ten)
        StudentDiscount.objects.create(student=self.top, discount=self.grant)

    def names(self, **kw):
        return sorted(r[0].split()[0] for r in reports.oylik(month=date(2026, 12, 1), today=DEC10, **kw)['rows'])

    def test_totals_add_up(self):
        rep = reports.oylik(month=date(2026, 12, 1), today=DEC10)
        full, disc, part, expected = (rep['totals'][i] for i in (2, 4, 6, 7))
        self.assertEqual(full, Decimal(4000000))
        self.assertEqual(disc, Decimal(1100000))                                   # 100 000 + 1 000 000
        self.assertEqual(part, Decimal(1000000 - 355000))                         # 11/31 -> 354 839 -> 355 000
        self.assertEqual(expected, full - disc - part)
        self.assertTrue(any('Grant' in label and '1 ta' in label for label, _ in rep['summary']))

    def test_filters(self):
        self.assertEqual(self.names(discount='any'), ['Bakirov', 'Valiyev'])
        self.assertEqual(self.names(discount='none'), ['Avazov', 'Davronov'])
        self.assertEqual(self.names(discount='partial'), ['Davronov'])
        self.assertEqual(self.names(discount=str(self.ten.pk)), ['Bakirov'])
        self.assertEqual(self.names(discount=str(self.grant.pk)), ['Valiyev'])

    def test_panel_page_and_excel(self):
        admin = User.objects.create_user(username='boss', password='x', role='admin', is_superuser=True)
        p = Position.objects.filter(is_owner=True).first() or Position.objects.first()
        StaffProfile.objects.create(user=admin, position=p, perms=list(p.default_perms))
        self.client.login(username='boss', password='x')
        r = self.client.get('/panel/tolovlar/hisobotlar/', {'r': 'oylik', 'oy': '2026-12', 'chegirma': str(self.grant.pk)})
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'Valiyev')
        self.assertNotContains(r, 'Avazov Ali')
        r = self.client.get('/panel/tolovlar/hisobotlar/oylik.xlsx', {'oy': '2026-12'})
        self.assertEqual(r.status_code, 200)
        r = self.client.get('/panel/tolovlar/chegirmalar/')
        self.assertContains(r, f'chegirma={self.grant.pk}')
