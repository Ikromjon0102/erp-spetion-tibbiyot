"""To'lov qaysi oy uchun (2026-12-10): tanlangan oy avval yopiladi, ortgani keyingi oylarga; jami qarz o'zgarmaydi.
Chek: o'quv markazda standart 58 mm, QR kattaroq. Ism-familiyalar — to'qima."""
from datetime import date
from decimal import Decimal
from unittest import mock

from django.test import TestCase

from academics.models import Group
from org.models import Branch, Organization

from .models import BillingSettings, Payment
from .services import account, allocate, pay_months, summaries
from .tests import FAST, staff, student

D = Decimal
OCT, NOV, DEC, JAN = date(2026, 10, 1), date(2026, 11, 1), date(2026, 12, 1), date(2027, 1, 1)


class AllocateTests(TestCase):
    def test_untargeted_payments_fill_oldest_first(self):
        self.assertEqual(allocate([(NOV, D(100)), (DEC, D(100))], [(D(150), None)]), ([D(100), D(50)], D(0)))

    def test_targeted_payment_closes_its_month_first(self):
        self.assertEqual(allocate([(NOV, D(100)), (DEC, D(100))], [(D(100), DEC)]), ([D(0), D(100)], D(0)))

    def test_targeted_overflow_goes_to_later_months_then_to_old_debt(self):
        charges = [(OCT, D(100)), (NOV, D(100)), (DEC, D(100))]
        self.assertEqual(allocate(charges, [(D(250), NOV)]), ([D(50), D(100), D(100)], D(0)))

    def test_future_month_payment_is_advance_or_covers_debt_until_its_month_is_billed(self):
        self.assertEqual(allocate([(DEC, D(100))], [(D(100), JAN)]), ([D(100)], D(0)))        # jami qarz o'zgarmaydi
        self.assertEqual(allocate([(DEC, D(100)), (JAN, D(100))], [(D(100), JAN)]), ([D(0), D(100)], D(0)))
        self.assertEqual(allocate([], [(D(100), JAN)]), ([], D(100)))


@FAST
class PayMonthTests(TestCase):
    def setUp(self):
        p = mock.patch('django.utils.timezone.localdate', return_value=date(2026, 12, 5))
        p.start()
        self.addCleanup(p.stop)
        self.g = Group.objects.create(name='5-A', year='2026')
        self.s = student('s1', 'Karimov', self.g)
        BillingSettings.objects.update_or_create(pk=1, defaults={'monthly_price': 1000000, 'due_day': 10, 'billing_start': NOV})
        self.rec = staff('rec', 'Reception')

    def test_month_options_default_current_and_old_debt_listed(self):
        bill = account(self.s)
        months = pay_months(bill['rows'])
        self.assertEqual([m for m, _ in months], [NOV, DEC] + [date(2027, m, 1) for m in range(1, 7)])
        self.assertEqual(dict(months)[NOV], D(1000000))
        self.client.login(username='rec', password='x')
        r = self.client.get(f'/panel/tolovlar/oquvchi/{self.s.pk}/')
        self.assertContains(r, '<option value="2026-12-01" selected>Dekabr 2026 — qarz 1 000 000 so&#x27;m</option>', html=False)
        self.assertContains(r, 'value="2027-06-01"')
        self.assertNotContains(r, 'value="2026-10-01"')

    def test_payment_for_december_keeps_november_debt(self):
        self.client.login(username='rec', password='x')
        self.client.post(f'/panel/tolovlar/oquvchi/{self.s.pk}/', {'amount': '1 000 000', 'method': 'cash', 'paid_on': '2026-12-05',
                                                                  'note': '', 'for_month': '2026-12-01'})
        p = Payment.objects.get()
        self.assertEqual(p.for_month, DEC)
        bill = account(self.s)
        self.assertEqual([(r['charge'].month, r['status']) for r in bill['rows']], [(NOV, 'unpaid'), (DEC, 'paid')])
        self.assertEqual((bill['debt'], bill['overdue']), (D(1000000), D(1000000)))
        sm = summaries([self.s.pk])[self.s.pk]
        self.assertEqual((sm['debt'], sm['overdue'], sm['advance']), (D(1000000), D(1000000), D(0)))     # account bilan bir xil
        r = self.client.get(f'/oquvchi/{self.s.pk}/chek/{p.pk}/')
        self.assertContains(r, "To'lov oyi")
        self.assertContains(r, 'Dekabr 2026')

    def test_missing_month_means_current(self):
        self.client.login(username='rec', password='x')
        self.client.post(f'/panel/tolovlar/oquvchi/{self.s.pk}/', {'amount': '5000', 'method': 'cash', 'paid_on': '2026-12-05', 'note': ''})
        self.assertEqual(Payment.objects.get().for_month, DEC)


@FAST
class CenterReceiptTests(TestCase):
    def test_center_defaults_to_58mm_with_own_key_and_qr(self):
        org = Organization.objects.create(name='Sinov markaz', kind='center')
        g = Group.objects.create(name='Beginner 1', year='2026', branch=Branch.objects.create(organization=org, name='Filial'))
        s = student('s2', 'Sobirov', g)
        p = Payment.objects.create(student=s, amount=295000, received_by=staff('kassa', 'Reception'), for_month=DEC)
        from accounts.models import User
        self.client.force_login(User.objects.create_superuser('boss', password='x'))
        r = self.client.get(f'/oquvchi/{s.pk}/chek/{p.pk}/')
        self.assertContains(r, "var key = 'receiptPaper2-58';")
        self.assertContains(r, "localStorage.getItem(key) || '58'")
        self.assertContains(r, 'class="rc-qr th-only"')
        self.assertContains(r, 'width:25mm')
