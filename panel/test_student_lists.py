"""Markaz bosh sahifasi kartalari va o'quvchilar ro'yxatidagi yangi filtr/ustunlar (2026-12-19). Ma'lumot — to'qima."""
from datetime import date, time, timedelta

from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from academics.models import Group, Lesson, Subject, Teaching
from accounts.models import Student, User
from billing.models import Freeze, Payment
from journal.models import Attendance
from org.models import Branch, Organization
from panel.models import Position, StaffProfile

from . import student_lists


@override_settings(PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])
class StudentListsTests(TestCase):
    def setUp(self):
        self.today = timezone.localdate()
        org = Organization.objects.create(name='Sinov markaz', kind='center')
        self.br = Branch.objects.create(organization=org, name='Markaz')
        self.g = Group.objects.create(branch=self.br, name='Kids 1')
        teacher = User.objects.create_user('ustoz', role=User.Role.TEACHER)
        tc = Teaching.objects.create(teacher=teacher, subject=Subject.objects.create(name='Ingliz tili'), group=self.g)
        self.lesson = Lesson.objects.create(teaching=tc, weekday=0, period=1, start=time(9), end=time(10), valid_from=date(2026, 1, 1))
        self.n = 0
        self.head = User.objects.create_user('rahbar', password='x', role='staff')
        self.head.branches.set([self.br])
        StaffProfile.objects.create(user=self.head, position=Position.objects.create(name='Sinov lavozim'),
                                    perms=['students.view', 'students.change', 'payments.view'])

    def student(self, joined_days_ago=5):
        self.n += 1
        u = User.objects.create_user(f'kid{self.n}', role='student', first_name=f'Ism{self.n}', last_name='Familiya')
        return Student.objects.create(user=u, branch=self.br, group=self.g, joined_on=self.today - timedelta(days=joined_days_ago))

    def mark(self, s, days_ago, status):
        Attendance.objects.create(student=s, lesson=self.lesson, date=self.today - timedelta(days=days_ago), status=status)

    def test_filters_and_cards(self):
        never = self.student()
        self.mark(never, 2, 'absent')
        self.mark(never, 1, 'excused')
        came = self.student()
        self.mark(came, 2, 'absent')
        self.mark(came, 1, 'present')
        old = self.student(joined_days_ago=90)
        self.mark(old, 1, 'absent')
        self.student()                                           # davomat hali olinmagan — ro'yxatga tushmaydi
        first = self.student(joined_days_ago=90)
        Payment.objects.create(student=first, amount=100_000, paid_on=self.today)
        Payment.objects.create(student=first, amount=100_000, paid_on=self.today - timedelta(days=60), voided=True)
        repeat = self.student(joined_days_ago=90)
        Payment.objects.create(student=repeat, amount=100_000, paid_on=self.today)
        Payment.objects.create(student=repeat, amount=100_000, paid_on=self.today - timedelta(days=60))
        frozen = self.student(joined_days_ago=90)
        Freeze.objects.create(student=frozen, start=self.today - timedelta(days=1), end=self.today + timedelta(days=3))
        gone = self.student(joined_days_ago=90)
        gone.leave()

        qs = Student.objects.filter(user__is_active=True)
        self.assertEqual(list(student_lists.first_absent(qs, self.today)), [never])
        self.assertEqual(list(student_lists.first_paid(qs, self.today)), [first])
        self.assertEqual(list(student_lists.frozen(qs, self.today)), [frozen])

        cards = {c['holat']: c['v'] for c in student_lists.center_cards(self.head, {'students.view', 'students.change', 'payments.view'}, self.today)}
        self.assertEqual(cards, {'birinchi_dars': 1, 'birinchi_tolov': 1, 'ketgan': 1, 'muzlatilgan': 1})

        self.client.force_login(self.head)
        body = self.client.get(reverse('panel:dashboard')).content.decode()
        self.assertIn('?holat=birinchi_dars', body)
        for holat, who in (('birinchi_dars', never), ('birinchi_tolov', first), ('muzlatilgan', frozen), ('ketgan', gone)):
            r = self.client.get(reverse('panel:students'), {'holat': holat})
            self.assertEqual([row['s'].pk for row in r.context['rows']], [who.pk], holat)

    def test_streak_and_last_payment_columns(self):
        s = self.student(joined_days_ago=90)
        self.mark(s, 5, 'present')
        self.mark(s, 4, 'absent')
        self.mark(s, 3, 'excused')                               # sababli — sanalmaydi, zanjirni ham uzmaydi
        self.mark(s, 2, 'absent')
        self.mark(s, 1, 'absent')
        Payment.objects.create(student=s, amount=100_000, paid_on=self.today - timedelta(days=10))
        Payment.objects.create(student=s, amount=100_000, paid_on=self.today - timedelta(days=2), voided=True)
        self.assertEqual(student_lists.absence_streaks([s.pk], self.today), {s.pk: 3})
        self.assertEqual(student_lists.last_payments([s.pk]), {s.pk: self.today - timedelta(days=10)})
        self.client.force_login(self.head)
        r = self.client.get(reverse('panel:students'))
        row = next(x for x in r.context['rows'] if x['s'].pk == s.pk)
        self.assertEqual((row['streak'], row['last_paid']), (3, self.today - timedelta(days=10)))
        self.assertContains(r, '3 kun kelmagan')
