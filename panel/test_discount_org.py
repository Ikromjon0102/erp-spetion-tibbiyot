"""Chegirmalar tashkilot bo'yicha (18.12): o'quvchi kartasida faqat o'z tashkiloti chegirmalari, sahifada shu oy summasi."""
from datetime import date

from django.test import TestCase

from academics.models import Group
from accounts.models import Student, User
from billing.models import Discount, StudentDiscount
from billing.services import first_of_month
from org.models import Branch, Organization


class DiscountOrgTests(TestCase):
    def setUp(self):
        self.a = Organization.objects.create(name='Maktab A', kind='school')
        self.b = Organization.objects.create(name='Markaz B', kind='center')
        self.br = Branch.objects.create(organization=self.a, name='Asosiy')
        self.g = Group.objects.create(name='5-A', branch=self.br, monthly_price=1000000)
        u = User.objects.create_user('st', first_name='Ali', last_name='Test', role='student')
        self.s = Student.objects.create(user=u, group=self.g, branch=self.br)
        self.mine = Discount.objects.create(organization=self.a, name='Ko\'p farzand', percent=10)
        self.other = Discount.objects.create(organization=self.b, name='Boshqa', percent=30)
        self.client.force_login(User.objects.create_superuser('boss', password='x'))

    def test_card_lists_only_own_org(self):
        r = self.client.get(f'/panel/oquvchilar/{self.s.pk}/')
        self.assertIn(self.mine, r.context['all_discounts'])
        self.assertNotIn(self.other, r.context['all_discounts'])

    def test_page_shows_month_sum(self):
        StudentDiscount.objects.create(student=self.s, discount=self.mine)
        from billing.models import Charge
        from billing.services import _label_of
        Charge.objects.create(student=self.s, month=first_of_month(date.today()), base_price=1000000, discount_percent=10,
                              discount_label=_label_of(self.mine), amount=900000)
        r = self.client.get('/panel/tolovlar/chegirmalar/')
        rows = {row['d'].pk: row['amount'] for g in r.context['orgs'] for row in g['rows']}
        self.assertEqual(rows[self.mine.pk], 100000)
        self.assertEqual(r.context['total'], 100000)
