"""Davomat jurnali (rahbariyat, 2026-12-10): sinfning oylik davomati, kun xulosasi, fan bo'yicha, Excel. Ismlar — to'qima."""
from datetime import date, time
from io import BytesIO
from unittest import mock

from django.test import TestCase
from openpyxl import load_workbook

from academics.models import Group, Lesson, Subject, Teaching
from accounts.models import Student, User
from journal.models import Attendance
from org.models import Branch, Holiday, Organization
from panel.models import Position, StaffProfile

from .attendance_journal import build, cell

MON, TUE = date(2026, 12, 7), date(2026, 12, 8)          # dushanba, seshanba
TODAY = date(2026, 12, 9)
S = Attendance.Status


class JournalTests(TestCase):
    def setUp(self):
        p = mock.patch('django.utils.timezone.localdate', return_value=TODAY)
        p.start()
        self.addCleanup(p.stop)
        self.org = Organization.objects.create(name='Jurnal maktabi', kind='school')
        br = Branch.objects.create(organization=self.org, name='Asosiy')
        self.g = Group.objects.create(name='5-A', branch=br)
        self.a = self.kid('a', 'Aliyev')
        self.b = self.kid('b', 'Botirov')
        t = User.objects.create_user('t1', role=User.Role.TEACHER)
        self.math, self.phys = Subject.objects.create(name='Matematika'), Subject.objects.create(name='Fizika')
        self.l1 = self.lesson(Teaching.objects.create(teacher=t, subject=self.math, group=self.g), 1)
        self.l2 = self.lesson(Teaching.objects.create(teacher=t, subject=self.phys, group=self.g), 2)

    def kid(self, name, last):
        u = User.objects.create_user(name, role=User.Role.STUDENT, first_name=name.upper(), last_name=last)
        return Student.objects.create(user=u, group=self.g)

    def lesson(self, teaching, period):
        les = []
        for wd in (0, 1, 2):
            les.append(Lesson.objects.create(teaching=teaching, weekday=wd, period=period, start=time(8 + period), end=time(8 + period, 45),
                                             valid_from=date(2026, 9, 1)))
        return les

    def mark(self, st, lessons, day, status):
        Attendance.objects.create(student=st, lesson=next(l for l in lessons if l.weekday == day.weekday()), date=day, status=status)

    def test_cell_summary(self):
        self.assertEqual(cell({S.PRESENT: 2}), ('✓', 'ok'))
        self.assertEqual(cell({S.PRESENT: 1, S.LATE: 1}), ('K', 'late'))
        self.assertEqual(cell({S.ABSENT: 2}), ('✗', 'bad'))
        self.assertEqual(cell({S.EXCUSED: 2}), ('S', 'exc'))
        self.assertEqual(cell({S.PRESENT: 4, S.ABSENT: 2}), ('4/6', 'part'))
        self.assertEqual(cell({}), ('', ''))

    def test_month_grid_with_day_summary_and_totals(self):
        self.mark(self.a, self.l1, MON, S.PRESENT)
        self.mark(self.a, self.l2, MON, S.ABSENT)
        self.mark(self.b, self.l1, MON, S.PRESENT)
        self.mark(self.b, self.l2, MON, S.PRESENT)
        d = build(self.g, date(2026, 12, 1), TODAY)
        # 1-dekabr seshanba … 9-dekabr: dars kunlari Du/Se/Ch (yakshanba yo'q)
        self.assertEqual([x['day'] for x in d['days']], [1, 2, 7, 8, 9])
        self.assertEqual(d['not_taken'], 4)
        a, b = d['rows']
        self.assertEqual(a['cells'][2], ('1/2', 'part'))
        self.assertEqual(b['cells'][2], ('✓', 'ok'))
        self.assertEqual((a['present'], a['absent'], a['pct']), (1, 1, 50))
        self.assertEqual(d['pct'], 75)

    def test_subject_filter_and_holiday_and_left_student(self):
        Holiday.objects.create(organization=self.org, name='Bayram', start=TUE, end=TUE)
        self.mark(self.a, self.l2, MON, S.LATE)
        self.mark(self.b, self.l1, MON, S.PRESENT)
        self.b.group = None
        self.b.save()
        d = build(self.g, date(2026, 12, 1), TODAY, subject_id=self.phys.pk)
        self.assertNotIn(8, [x['day'] for x in d['days']])          # bayram, davomat yo'q
        self.assertEqual([r['name'] for r in d['rows']], ['Aliyev A'])  # fizikada Botirovda yozuv yo'q, guruhda ham emas
        self.assertEqual(d['rows'][0]['cells'][2], ('K', 'late'))
        d = build(self.g, date(2026, 12, 1), TODAY)
        self.assertTrue(next(r for r in d['rows'] if r['student'] == self.b)['gone'])

    def test_page_permission_and_excel(self):
        self.mark(self.a, self.l1, MON, S.PRESENT)
        u = User.objects.create_user('zam', password='x', role=User.Role.STAFF)
        u.branches.add(self.g.branch)
        StaffProfile.objects.create(user=u, position=Position.objects.create(name='Zam-sinov'), perms=['monitoring.view'])
        self.client.force_login(u)
        r = self.client.get('/panel/davomat-jurnali/', {'guruh': self.g.pk, 'oy': '2026-12'})
        self.assertContains(r, 'Aliyev A')
        self.assertContains(r, 'Davomat jurnali')
        r = self.client.get('/panel/davomat-jurnali/', {'guruh': self.g.pk, 'oy': '2026-12', 'export': 'xlsx'})
        ws = load_workbook(BytesIO(r.content)).active
        self.assertEqual(ws['A1'].value, '5-A — 12.2026 davomati')
        self.assertEqual(ws.cell(row=5, column=2).value, 'Aliyev A')
        other = User.objects.create_user('kassa', password='x', role=User.Role.STAFF)
        StaffProfile.objects.create(user=other, position=Position.objects.create(name='Kassa-sinov'), perms=['payments.view'])
        self.client.force_login(other)
        self.assertNotEqual(self.client.get('/panel/davomat-jurnali/').status_code, 200)
