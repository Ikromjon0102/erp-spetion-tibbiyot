"""Markaz bosh sahifasi: davomat dars kunlari bo'yicha (18.12)."""
from datetime import date, time
from unittest import mock

from django.core.cache import cache
from django.test import TestCase, override_settings

from academics import center_schedule as cs
from academics.models import Group, Lesson, Subject, Teaching
from accounts.models import Student, User
from journal.models import Attendance
from org.models import Branch, Organization

from .tests import make_staff

FAST = override_settings(PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])
MONDAY = date(2026, 12, 14)


@FAST
class CenterAttendanceTests(TestCase):
    def setUp(self):
        cache.clear()
        org = Organization.objects.create(name='Markaz', kind='center')
        self.br = Branch.objects.create(organization=org, name='Markaz')
        t = User.objects.create_user('ustoz', password='x', role='teacher')
        subj = Subject.objects.create(name='Ingliz tili')
        self.odd = Group.objects.create(name='Toq', branch=self.br, weekdays='024', start_time=time(9), lesson_minutes=90)
        self.even = Group.objects.create(name='Juft', branch=self.br, weekdays='135', start_time=time(9), lesson_minutes=90)
        for g in (self.odd, self.even):
            Teaching.objects.create(group=g, subject=subj, teacher=t)
            cs.sync_lessons(g)
        Lesson.objects.update(valid_from=None)
        self.kids = []
        for i, g in enumerate([self.odd] * 3 + [self.even] * 2):
            u = User.objects.create_user(f'k{i}', role='student')
            self.kids.append(Student.objects.create(user=u, group=g, branch=self.br))
        lead = make_staff('rahbar', 'Filial rahbari')
        lead.branches.set([self.br])
        self.client.login(username='rahbar', password='x')

    def get(self, day):
        with mock.patch('django.utils.timezone.localdate', return_value=day):
            return self.client.get('/panel/')

    def test_today_counts_only_groups_with_lessons_today(self):
        lesson = Lesson.objects.get(teaching__group=self.odd, weekday=0)
        Attendance.objects.create(student=self.kids[0], lesson=lesson, date=MONDAY, status='present')
        Attendance.objects.create(student=self.kids[1], lesson=lesson, date=MONDAY, status='absent')
        r = self.get(MONDAY)
        t = r.context['center_today']
        self.assertEqual((t['groups'], t['students'], t['marked_groups'], t['came'], t['absent']), (1, 3, 1, 1, 1))
        self.assertContains(r, 'Bugun darsi bor')
        self.assertNotContains(r, "Face ID bo'yicha kelganlar")
        tuesday = r.context['center_week'][1]
        self.assertEqual((tuesday['groups'], tuesday['students'], tuesday['future']), (1, 2, True))

    def test_school_dashboard_unchanged(self):
        org = Organization.objects.create(name='Maktab', kind='school')
        Branch.objects.create(organization=org, name='Asosiy')
        boss = make_staff('dir', 'Direktor')
        boss.branches.set(Branch.objects.filter(organization=org))
        self.client.login(username='dir', password='x')
        r = self.get(MONDAY)
        self.assertNotIn('center_week', r.context)
