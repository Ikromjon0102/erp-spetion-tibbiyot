"""Kelgan sana, chala oy, chiqib ketish va muzlatish (founder qarori 2026-12-01)."""
import io
from datetime import date
from decimal import Decimal
from unittest import mock

from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse

from academics.models import Enrollment, Group
from accounts.models import Student, User
from org.models import Branch, Organization
from panel.models import Position, StaffProfile

from .models import BillingSettings, Charge, Discount, Freeze, Payment, StudentDiscount
from .services import JOIN_REASON, LEFT_REASON, billable_days, ensure_charges, prorate, rebuild_charges, recalc_charges

FAST = override_settings(PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])
DEC10 = date(2026, 12, 10)


def months(student, **kw):
    return {c.month: c for c in Charge.objects.filter(student=student, cancelled=False, **kw)}


class ProrateMathTests(TestCase):
    def test_calendar_days_from_join_day(self):
        self.assertEqual(billable_days(date(2026, 11, 1), date(2026, 11, 5)), (26, 30))       # 5-sanadan: 5..30
        self.assertEqual(billable_days(date(2026, 11, 1), date(2026, 10, 20)), (30, 30))      # oldin kelgan — to'liq
        self.assertEqual(billable_days(date(2026, 11, 1), date(2026, 12, 2)), (0, 30))        # keyin keladi

    def test_founder_example_rounds_to_thousand(self):
        # 2 000 000 so'm, 5-noyabrdan: 2 000 000 × 26 / 30 = 1 733 333 -> 1 733 000
        self.assertEqual(prorate(Decimal(2000000), 26, 30), Decimal(1733000))
        self.assertEqual(prorate(Decimal(2000000), None, None), Decimal(2000000))


class JoinedTests(TestCase):
    def setUp(self):
        self.g = Group.objects.create(name='5-A', year='2026')
        BillingSettings.objects.update_or_create(pk=1, defaults={'monthly_price': 2000000, 'due_day': 10, 'billing_start': date(2026, 9, 1)})
        u = User.objects.create_user(username='s1', password='x', role='student', first_name='Ali', last_name='Valiyev')
        self.s = Student.objects.create(user=u, group=self.g, joined_on=date(2026, 11, 5))

    def test_months_before_join_not_charged_and_first_month_split(self):
        ensure_charges([self.s.pk], DEC10)
        got = months(self.s)
        self.assertEqual(sorted(got), [date(2026, 11, 1), date(2026, 12, 1)])                 # sentabr, oktabr yo'q
        nov = got[date(2026, 11, 1)]
        self.assertEqual((nov.amount, nov.days, nov.month_days, nov.days_label), (Decimal(1733000), 26, 30, '26/30 kun'))
        self.assertEqual(got[date(2026, 12, 1)].amount, Decimal(2000000))
        self.assertIsNone(got[date(2026, 12, 1)].days)

    def test_payment_for_new_month_no_longer_eaten_by_old_months(self):
        Payment.objects.create(student=self.s, amount=2000000, paid_on=DEC10)
        ensure_charges([self.s.pk], DEC10)
        from .services import summaries
        self.assertEqual(summaries([self.s.pk], DEC10)[self.s.pk]['debt'], Decimal(1733000))  # faqat noyabr (chala) qoldi

    def test_without_join_date_old_behaviour(self):
        Student.objects.filter(pk=self.s.pk).update(joined_on=None)
        ensure_charges([self.s.pk], DEC10)
        self.assertEqual(len(months(self.s)), 4)                                              # sentabr..dekabr

    def test_leaving_month_is_full_and_later_months_cancelled(self):
        ensure_charges([self.s.pk], date(2027, 1, 15))
        self.assertIn(date(2027, 1, 1), months(self.s))
        with mock.patch('django.utils.timezone.localdate', return_value=date(2026, 12, 12)):
            self.s.leave()                                                                    # 12-dekabrda chiqdi
        got = months(self.s)
        self.assertEqual(got[date(2026, 12, 1)].amount, Decimal(2000000))                     # chiqqan oy — to'liq
        jan = Charge.objects.get(student=self.s, month=date(2027, 1, 1))
        self.assertEqual((jan.cancelled, jan.cancel_reason), (True, LEFT_REASON))
        ensure_charges([self.s.pk], date(2027, 2, 15))
        self.assertFalse(Charge.objects.filter(student=self.s, month=date(2027, 2, 1)).exists())
        with mock.patch('django.utils.timezone.localdate', return_value=date(2027, 1, 20)):
            self.s.restore()                                                                  # qaytdi — yanvar tiklanadi
        self.assertIn(date(2027, 1, 1), months(self.s))

    def test_changing_join_date_rebuilds(self):
        ensure_charges([self.s.pk], DEC10)
        self.s.joined_on = date(2026, 12, 16)
        self.s.save()
        rebuild_charges(self.s, DEC10)
        nov = Charge.objects.get(student=self.s, month=date(2026, 11, 1))
        self.assertEqual((nov.cancelled, nov.cancel_reason), (True, JOIN_REASON))
        dec = months(self.s)[date(2026, 12, 1)]
        self.assertEqual((dec.days, dec.amount), (16, prorate(Decimal(2000000), 16, 31)))
        self.s.joined_on = date(2026, 10, 1)                                                  # xato tuzatildi — oylar qaytadi
        self.s.save()
        rebuild_charges(self.s, DEC10)
        self.assertEqual(sorted(months(self.s)), [date(2026, 10, 1), date(2026, 11, 1), date(2026, 12, 1)])
        self.assertTrue(all(c.days is None for c in months(self.s).values()))

    def test_manual_cancel_is_not_touched(self):
        ensure_charges([self.s.pk], DEC10)
        Charge.objects.filter(student=self.s, month=date(2026, 12, 1)).update(cancelled=True, cancel_reason='Qog\'ozda')
        rebuild_charges(self.s, DEC10)
        dec = Charge.objects.get(student=self.s, month=date(2026, 12, 1))
        self.assertEqual((dec.cancelled, dec.cancel_reason), (True, "Qog'ozda"))

    def test_discount_keeps_proration(self):
        ensure_charges([self.s.pk], DEC10)
        d = Discount.objects.create(name='Aka-uka', percent=50)
        StudentDiscount.objects.create(student=self.s, discount=d)
        recalc_charges(self.s)
        nov = months(self.s)[date(2026, 11, 1)]
        self.assertEqual(nov.amount, prorate(Decimal(1000000), 26, 30))                       # 866 667 -> 867 000

    def test_freeze_days_are_removed(self):
        Freeze.objects.create(student=self.s, start=date(2026, 12, 10), end=date(2026, 12, 16))   # 7 kun
        ensure_charges([self.s.pk], DEC10)
        dec = months(self.s)[date(2026, 12, 1)]
        self.assertEqual((dec.days, dec.month_days, dec.amount), (24, 31, prorate(Decimal(2000000), 24, 31)))

    def test_freeze_across_months_after_charges_exist(self):
        ensure_charges([self.s.pk], date(2027, 1, 5))
        Freeze.objects.create(student=self.s, start=date(2026, 12, 25), end=date(2027, 1, 7))     # 7 + 7 kun
        rebuild_charges(self.s, date(2027, 1, 5))
        got = months(self.s)
        self.assertEqual(got[date(2026, 12, 1)].days, 24)
        self.assertEqual(got[date(2027, 1, 1)].days, 24)

    def test_extra_group_split_by_its_join_date(self):
        g2 = Group.objects.create(name='Ingliz', year='2026', monthly_price=600000)
        Enrollment.objects.create(student=self.s, group=g2, joined_on=date(2026, 12, 21))
        ensure_charges([self.s.pk], DEC10)
        extra = Charge.objects.get(student=self.s, group=g2)
        self.assertEqual((extra.month, extra.days, extra.amount), (date(2026, 12, 1), 11, prorate(Decimal(600000), 11, 31)))


@FAST
class FreezePanelTests(TestCase):
    def setUp(self):
        self.centre = Organization.objects.create(name='Markaz', kind=Organization.Kind.CENTER)
        self.branch = Branch.objects.create(organization=self.centre, name='Junior')
        self.g = Group.objects.create(name='IELTS 1', year='2026', branch=self.branch)
        u = User.objects.create_user(username='s1', password='x', role='student', first_name='Ali', last_name='Valiyev')
        self.s = Student.objects.create(user=u, group=self.g, joined_on=date(2026, 12, 1))
        admin = User.objects.create_user(username='boss', password='x', role='admin', is_superuser=True)
        p = Position.objects.filter(is_owner=True).first() or Position.objects.first()
        StaffProfile.objects.create(user=admin, position=p, perms=list(p.default_perms))
        self.client.login(username='boss', password='x')
        self.url = reverse('panel:freeze_add', args=[self.s.pk])

    def test_freeze_limits(self):
        r = self.client.post(self.url, {'start': '2026-12-01', 'end': '2026-12-15'})          # 15 kun — ko'p
        self.assertEqual(r.status_code, 302)
        self.assertFalse(Freeze.objects.exists())
        self.client.post(self.url, {'start': '2026-12-01', 'end': '2026-12-14', 'note': 'kasal'})
        self.assertEqual(Freeze.objects.get().length, 14)
        self.client.post(self.url, {'start': '2026-12-10', 'end': '2026-12-12'})              # ustma-ust
        self.assertEqual(Freeze.objects.count(), 1)
        f = Freeze.objects.get()
        self.client.post(reverse('panel:freeze_delete', args=[self.s.pk, f.pk]))
        self.assertFalse(Freeze.objects.exists())

    def move_to(self, kind):
        org = Organization.objects.create(name='Boshqa', kind=kind)
        self.s.group = Group.objects.create(name='5-B', year='2026', branch=Branch.objects.create(organization=org, name='A'))
        self.s.save()
        return org

    def test_school_can_freeze(self):
        """Maktabda ham muzlatiladi (2026-12-29): oylik kunlarga bo'linadi, to'langan ortiqchasi avans, bekor qilinsa — qaytadi."""
        from .services import account
        org = self.move_to(Organization.Kind.SCHOOL)
        cfg = BillingSettings.get(org)
        cfg.monthly_price, cfg.billing_start = 2_000_000, date(2026, 12, 1)
        cfg.save()
        today = date(2026, 12, 29)
        Payment.objects.create(student=self.s, amount=2_000_000, paid_on=date(2026, 12, 5))
        self.assertEqual(account(self.s, today)['charged'], 2_000_000)
        self.assertContains(self.client.get(reverse('panel:student', args=[self.s.pk])), self.url)
        self.client.post(self.url, {'start': '2026-12-10', 'end': '2026-12-23', 'note': 'kasal'})       # 14 kun
        bill = account(self.s, today)
        self.assertEqual((bill['charged'], bill['debt'], bill['advance']), (1_097_000, 0, 903_000))     # 2 mln x 17/31
        self.client.post(reverse('panel:freeze_delete', args=[self.s.pk, Freeze.objects.get().pk]))
        self.assertEqual(account(self.s, today)['charged'], 2_000_000)

    def test_kindergarten_cannot_freeze(self):
        self.move_to(Organization.Kind.KINDERGARTEN)
        self.assertNotContains(self.client.get(reverse('panel:student', args=[self.s.pk])), self.url)
        self.client.post(self.url, {'start': '2026-12-01', 'end': '2026-12-05'})
        self.assertFalse(Freeze.objects.exists())


class SetJoinedDatesCommandTests(TestCase):
    def setUp(self):
        self.org = Organization.objects.create(name='Tibbiyot test', kind=Organization.Kind.SCHOOL)
        BillingSettings.objects.create(organization=self.org, monthly_price=1000000, due_day=10, billing_start=date(2026, 9, 1))
        br = Branch.objects.create(organization=self.org, name='Asosiy')
        g = Group.objects.create(name='7-A', year='2026', branch=br)
        self.old = Student.objects.create(user=User.objects.create_user(username='o', password='x', role='student'), group=g)
        self.new = Student.objects.create(user=User.objects.create_user(username='n', password='x', role='student'), group=g)
        User.objects.filter(pk=self.old.user_id).update(date_joined='2026-11-16T10:00:00+05:00')
        User.objects.filter(pk=self.new.user_id).update(date_joined='2026-11-20T10:00:00+05:00')

    def run_cmd(self, *extra):
        out = io.StringIO()
        with mock.patch('django.utils.timezone.localdate', return_value=DEC10):
            call_command('set_joined_dates', '--org', 'Tibbiyot test', '--date', '2026-11-01', '--new-after', '2026-11-17', *extra, stdout=out)
        return out.getvalue()

    def test_dry_run_writes_nothing_then_commit(self):
        ensure_charges([self.old.pk, self.new.pk], DEC10)
        self.assertIn('SINOV', self.run_cmd())
        self.old.refresh_from_db()
        self.assertIsNone(self.old.joined_on)
        self.assertEqual(Charge.objects.filter(cancelled=False).count(), 8)
        self.run_cmd('--commit')
        self.old.refresh_from_db(); self.new.refresh_from_db()
        self.assertEqual((self.old.joined_on, self.new.joined_on), (date(2026, 11, 1), date(2026, 11, 20)))
        self.assertEqual(sorted(months(self.old)), [date(2026, 11, 1), date(2026, 12, 1)])
        nov_new = months(self.new)[date(2026, 11, 1)]
        self.assertEqual((nov_new.days, nov_new.amount), (11, prorate(Decimal(1000000), 11, 30)))
        sep = Charge.objects.get(student=self.old, month=date(2026, 9, 1))
        self.assertEqual((sep.cancelled, sep.cancel_reason), (True, JOIN_REASON))

    def test_left_student_gets_no_new_charges(self):
        Student.objects.filter(pk=self.old.pk).update(left_at=date(2026, 12, 1))
        self.run_cmd('--commit')
        self.assertFalse(Charge.objects.filter(student=self.old).exists())
