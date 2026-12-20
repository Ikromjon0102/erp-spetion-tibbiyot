"""O'quv markaz dars jadvali (2026-12-20): xonalar × vaqt, to'qnashuv, ustozlar, ro'yxat, davomat belgisi, bo'sh xonalar."""
import datetime
from unittest import mock

from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from academics import center_schedule as cs
from academics.models import Group, Lesson, Room, Subject, Teaching
from accounts.models import Student, User
from journal.models import Attendance
from org.models import Branch, Organization

MONDAY_1540 = timezone.make_aware(datetime.datetime(2026, 12, 21, 15, 40))   # dushanba (toq kun)


@override_settings(PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])
class CenterTimetableTests(TestCase):
    def setUp(self):
        org = Organization.objects.create(name='Sinov markaz', kind='center')
        self.b = Branch.objects.create(organization=org, name='Filial')
        for n in ('1', '2', '3'):
            Room.objects.create(branch=self.b, name=n)
        self.t1 = User.objects.create_user('t1', role='teacher', first_name='Ali', last_name='Valiyev')
        self.t2 = User.objects.create_user('t2', role='teacher', first_name='Olim', last_name='Karimov')
        subj = Subject.objects.create(name='Ingliz tili')

        def grp(name, days, h, m, mins, room, teacher):
            g = Group.objects.create(name=name, branch=self.b, weekdays=days, start_time=datetime.time(h, m),
                                     lesson_minutes=mins, room=room)
            Teaching.objects.create(group=g, subject=subj, teacher=teacher)
            cs.sync_lessons(g)
            return g
        self.a = grp('Beginner A', '024', 14, 0, 120, '1', self.t1)
        self.b2 = grp('Beginner B', '024', 15, 0, 120, '1', self.t2)       # 1-xonada A bilan to'qnashadi
        self.c = grp('Elementary C', '024', 16, 0, 90, '2', self.t1)
        self.d = grp('Juft D', '135', 13, 0, 120, '', self.t2)            # xonasiz, juft kunlar
        for i in range(3):
            Student.objects.create(user=User.objects.create_user(f's{i}', role='student'), group=self.a, branch=self.b)
        boss = User.objects.create_user('boss', password='x', role='staff', is_superuser=True, is_staff=True)
        self.client.force_login(boss)
        self.url = reverse('panel:schedule')

    def get(self, **params):
        with mock.patch('django.utils.timezone.now', return_value=MONDAY_1540):
            return self.client.get(self.url, params)

    def test_rooms_view_toq_with_clash(self):
        r = self.get(kun='toq', kor='xona')
        self.assertTemplateUsed(r, 'panel/schedule_center.html')
        rows = {row['title']: row for row in r.context['rows']}
        self.assertEqual(list(rows)[:3], ['1-xona', '2-xona', '3-xona'])
        self.assertEqual([it['name'] for it in rows['1-xona']['items']], ['Beginner A', 'Beginner B'])
        self.assertEqual(rows['1-xona']['lanes'], 2)
        self.assertTrue(all(it['clash'] for it in rows['1-xona']['items']))
        self.assertFalse(rows['2-xona']['items'][0]['clash'])
        self.assertEqual(r.context['clashes'], ['1-xona'])
        self.assertNotIn('Juft D', r.content.decode())
        a = rows['1-xona']['items'][0]
        self.assertEqual((a['start'], a['end'], a['n'], a['teacher']), ('14:00', '16:00', 3, 'Valiyev A.'))
        # Hozir 15:40 — 3-xona kechgacha bo'sh, 2-xona 16:00 gacha
        self.assertEqual(r.context['free'], [{'room': '2-xona', 'until': '16:00'}, {'room': '3-xona', 'until': None}])
        self.assertIsNotNone(r.context['now_left'])

    def test_juft_roomless_row(self):
        r = self.get(kun='juft')
        rows = {row['title']: row for row in r.context['rows']}
        self.assertEqual([it['name'] for it in rows['Xonasiz']['items']], ['Juft D'])
        self.assertTrue(rows['Xonasiz']['warn'])
        e = Group.objects.create(name='Juft E', branch=self.b, weekdays='135', start_time=datetime.time(13, 30), lesson_minutes=90)
        Teaching.objects.create(group=e, subject=Subject.objects.first(), teacher=self.t1)
        cs.sync_lessons(e)
        r = self.get(kun='juft')
        rows = {row['title']: row for row in r.context['rows']}
        self.assertEqual(rows['Xonasiz']['lanes'], 2)                       # xonasizlar ustma-ust — alohida yo'lak
        self.assertFalse(any(it['clash'] for it in rows['Xonasiz']['items']))   # lekin to'qnashuv emas
        self.assertEqual(r.context['clashes'], [])
        self.assertIsNone(r.context['now_left'])     # bugun toq kun — juft jadvalda «hozir» chizig'i yo'q

    def test_default_kind_is_today(self):
        self.assertEqual(self.get(kor='xona').context['kind'], 'toq')

    def test_teachers_view(self):
        r = self.get(kun='toq', kor='ustoz')
        rows = {row['title']: [it['name'] for it in row['items']] for row in r.context['rows']}
        self.assertEqual(rows, {'Karimov O.': ['Beginner B'], 'Valiyev A.': ['Beginner A', 'Elementary C']})
        self.assertEqual(r.context['clashes'], [])

    def test_list_view_and_attendance_dots(self):
        les = Lesson.objects.get(teaching__group=self.a, weekday=0, active=True)
        Attendance.objects.create(student=self.a.students.first(), lesson=les, date=MONDAY_1540.date())
        r = self.get(kun='toq', kor='royxat')
        st = {it['name']: it['status'] for blk in r.context['timeline'] for it in blk['items']}
        self.assertEqual(st, {'Beginner A': 'ok', 'Beginner B': 'wait', 'Elementary C': ''})
        self.assertEqual([b['time'] for b in r.context['timeline']], ['14:00', '15:00', '16:00'])
        self.assertTrue(r.context['timeline'][2]['now_before'])
        self.assertContains(r, '15:40 hozir')

    def test_single_group_keeps_old_view(self):
        r = self.get(sinf=self.a.pk)
        self.assertTemplateUsed(r, 'panel/schedule.html')

    def test_school_keeps_old_view(self):
        Group.objects.all().delete()
        school = Organization.objects.create(name='Maktab', kind='school')
        Group.objects.create(name='5-A', branch=Branch.objects.create(organization=school, name='Asosiy'))
        r = self.get(kun='toq')
        self.assertTemplateUsed(r, 'panel/schedule.html')
