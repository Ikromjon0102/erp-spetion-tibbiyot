"""O'quv markaz: daraja aniqlanguncha vaqtincha qo'yilgan guruh va guruhsiz o'quvchi uchun ortiqcha hisob yozilmaydi (2026-12-06).
Ism-familiyalar — to'qima."""
import datetime
from decimal import Decimal
from unittest import mock

from django.test import TestCase, override_settings
from django.urls import reverse

from academics.models import Course, Enrollment, Group, Lesson, Level, Subject, Teaching
from accounts.models import Student, User
from billing.models import BillingSettings, Charge
from billing.services import ensure_charges, rebuild_charges
from journal.models import Attendance
from org.models import Branch, Organization

DEC = datetime.date(2026, 12, 1)
TODAY = datetime.date(2026, 12, 4)


@override_settings(PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])
class PlacementTests(TestCase):
    def setUp(self):
        p = mock.patch('django.utils.timezone.localdate', return_value=TODAY)
        p.start()
        self.addCleanup(p.stop)
        org = Organization.objects.create(name='Sinov markaz', kind='center')
        BillingSettings.objects.update_or_create(organization=org, defaults={'monthly_price': 295_000, 'billing_start': DEC})
        br = Branch.objects.create(organization=org, name='Filial')
        eng = Course.objects.create(organization=org, name='Ingliz tili')
        self.beg = Group.objects.create(name='Beginner 1-3 T', branch=br,
                                        level=Level.objects.create(course=eng, name='Beginner', monthly_price=295_000))
        self.adv = Group.objects.create(name='Advanced 1-3 T', branch=br,
                                        level=Level.objects.create(course=eng, name='Advanced', monthly_price=495_000))
        self.subj = Subject.objects.create(name='Ingliz tili')
        u = User.objects.create_user('kid', role='student', first_name='Ali', last_name='Valiyev')
        self.s = Student.objects.create(user=u, group=None, branch=br, joined_on=TODAY)
        boss = User.objects.create_user('boss', password='x', role='staff', is_superuser=True, is_staff=True)
        self.client.force_login(boss)

    def live(self):
        return sorted((c.group.name if c.group_id else 'asosiy', int(c.amount)) for c in self.s.charges.filter(cancelled=False))

    def test_no_main_charge_without_group(self):
        ensure_charges([self.s.pk])
        self.assertEqual(self.live(), [])

    def test_first_group_becomes_main(self):
        self.client.post(reverse('panel:enrollment_add', args=[self.s.pk]), {'group': self.beg.pk})
        self.s.refresh_from_db()
        self.assertEqual(self.s.group, self.beg)
        self.assertFalse(Enrollment.objects.filter(student=self.s).exists())
        self.assertEqual(len(self.live()), 1)

    def test_placement_group_left_same_month_without_lessons_not_billed(self):
        """Ismatullayev holati: guruhsiz → Beginner (qo'shimcha) → o'sha kuni Elementary. Faqat oxirgi guruh to'lanadi."""
        Charge.objects.create(student=self.s, month=DEC, base_price=295_000, amount=266_000)       # eski: guruhsiz asosiy hisob
        self.s.group = self.adv
        self.s.save()
        e = Enrollment.objects.create(student=self.s, group=self.beg, joined_on=TODAY)
        ensure_charges([self.s.pk])
        self.assertEqual(len(self.live()), 2)                    # asosiy (Advanced) + Beginner
        self.client.post(reverse('panel:enrollment_leave', args=[self.s.pk, e.pk]))
        self.assertEqual([n for n, _ in self.live()], ['asosiy'])
        main = self.s.charges.get(group__isnull=True)
        self.assertEqual(main.base_price, Decimal(295_000))       # asosiy hisob guruh almashganda qayta narxlanadi (keyingi test)

    def test_attended_group_stays_billed(self):
        self.s.group = self.adv
        self.s.save()
        e = Enrollment.objects.create(student=self.s, group=self.beg, joined_on=DEC)
        t = Teaching.objects.create(group=self.beg, subject=self.subj)
        les = Lesson.objects.create(teaching=t, weekday=1, period=1, start=datetime.time(13), end=datetime.time(15))
        Attendance.objects.create(student=self.s, lesson=les, date=datetime.date(2026, 12, 2), status='present')
        ensure_charges([self.s.pk])
        self.client.post(reverse('panel:enrollment_leave', args=[self.s.pk, e.pk]))
        self.assertIn('Beginner 1-3 T', [n for n, _ in self.live()])   # o'qigan — to'laydi, keyin o'tadi

    def test_main_group_change_reprices_month(self):
        self.s.group = self.beg
        self.s.save()
        ensure_charges([self.s.pk])
        self.client.post(reverse('panel:student_edit', args=[self.s.pk]),
                         {'first_name': 'Ali', 'last_name': 'Valiyev', 'group': self.adv.pk, 'joined_on': TODAY.isoformat()})
        c = self.s.charges.get(group__isnull=True)
        self.assertEqual((c.base_price, c.cancelled), (Decimal(495_000), False))
        self.assertEqual(self.s.charges.count(), 1)              # o'tkazib yuborilgan bosqich uchun alohida hisob yo'q

    def test_rebuild_cancels_groupless_main(self):
        Charge.objects.create(student=self.s, month=DEC, base_price=295_000, amount=266_000)
        rebuild_charges(self.s)
        self.assertEqual(self.live(), [])
        self.assertEqual(self.s.charges.get().cancel_reason, "Asosiy guruhi yo'q")

    def test_left_student_keeps_leaving_month(self):
        """Markazdan chiqib ketgan (guruhi bo'shagan) o'quvchining chiqqan oyi to'liq qoladi."""
        self.s.group = self.beg
        self.s.save()
        ensure_charges([self.s.pk])
        self.s.leave()
        self.assertEqual([n for n, _ in self.live()], ['asosiy'])
