"""Davomat nazorati: jadvaldagi darslar, dam olish kunlari, jadvalga kirgan/chiqqan sana, bugungi darslar, sahifa va Excel."""
from datetime import date, datetime, time, timedelta

from django.test import TestCase
from django.utils import timezone

from academics.models import Group, Lesson, Subject, Teaching
from accounts.models import Student, User
from journal.models import Attendance
from org.models import Branch, Organization

from .attendance_control import build

MON = date(2026, 11, 23)          # dushanba
TUE = MON + timedelta(days=1)


def at(day, hh, mm=0):
    return timezone.make_aware(datetime.combine(day, time(hh, mm)))


class AttendanceControlTests(TestCase):
    def setUp(self):
        org = Organization.objects.create(name='Nazorat maktabi', kind='school')
        self.br = Branch.objects.create(organization=org, name='Asosiy')
        self.group = Group.objects.create(name='5-A', branch=self.br)
        su = User.objects.create_user('st1', role=User.Role.STUDENT)
        self.st = Student.objects.create(user=su, group=self.group, branch=self.br)
        self.t1 = User.objects.create_user('t1', first_name='Ali', last_name='Valiyev', role=User.Role.TEACHER)
        self.t2 = User.objects.create_user('t2', first_name='Vali', last_name='Aliyev', role=User.Role.TEACHER)
        math, phys = Subject.objects.create(name='Matematika'), Subject.objects.create(name='Fizika')
        self.l1 = self.lesson(Teaching.objects.create(teacher=self.t1, subject=math, group=self.group), 0, 1, 9)
        self.l2 = self.lesson(Teaching.objects.create(teacher=self.t2, subject=phys, group=self.group), 0, 2, 10)

    def lesson(self, teaching, weekday, period, hour, **kw):
        return Lesson.objects.create(teaching=teaching, weekday=weekday, period=period, start=time(hour), end=time(hour, 45),
                                     valid_from=kw.pop('valid_from', None) or date(2026, 9, 1), **kw)

    def mark(self, lesson, day):
        Attendance.objects.create(student=self.st, lesson=lesson, date=day)

    def test_teacher_who_missed_is_listed_first(self):
        self.mark(self.l2, MON)
        d = build(None, MON, MON, at(TUE, 12))
        self.assertEqual((d['total'], d['taken'], d['missing']), (2, 1, 1))
        self.assertEqual([e['teacher'] for e in d['teachers']], [self.t1])
        self.assertEqual(d['teachers'][0]['missing'][0]['lesson'], self.l1)

    def test_day_without_any_attendance_is_skipped_as_holiday(self):
        self.mark(self.l2, MON - timedelta(days=7))           # tizimdan foydalanish boshlangan
        d = build(None, MON, MON, at(TUE, 12))
        self.assertEqual(d['total'], 0)
        self.assertEqual(d['skipped'], [(MON, self.br)])

    def test_days_before_branch_started_using_system_are_ignored(self):
        self.mark(self.l2, MON + timedelta(days=7))
        d = build(None, MON, MON, at(TUE, 12))
        self.assertEqual((d['total'], d['skipped']), (0, []))

    def test_schedule_dates_respected(self):
        self.mark(self.l2, MON)
        self.l1.valid_from = MON + timedelta(days=1)          # dars keyinroq jadvalga kirgan
        self.l1.save()
        self.assertEqual(build(None, MON, MON, at(TUE, 12))['missing'], 0)
        self.l1.valid_from, self.l1.active, self.l1.valid_to = None, False, MON   # shu kuni hali jadvalda edi
        self.l1.save()
        self.assertEqual(build(None, MON, MON, at(TUE, 12))['missing'], 1)
        self.l1.valid_to = MON - timedelta(days=1)            # oldinroq chiqqan
        self.l1.save()
        self.assertEqual(build(None, MON, MON, at(TUE, 12))['missing'], 0)

    def test_today_only_started_or_finished_lessons(self):
        self.mark(self.l2, MON - timedelta(days=7))
        now = at(MON, 9, 30)                                  # 1-dars boshlangan, tugamagan; 2-dars boshlanmagan
        self.assertEqual(build(None, MON, MON, now)['missing'], 1)
        self.assertEqual(build(None, MON, MON, now, finished_only=True)['missing'], 0)

    def test_demo_teacher_excluded(self):
        self.t1.is_demo = True
        self.t1.save()
        self.mark(self.l2, MON)
        self.assertEqual(build(None, MON, MON, at(TUE, 12))['total'], 1)

    def test_new_lesson_gets_valid_from_and_delete_sets_valid_to(self):
        lesson = Lesson.objects.create(teaching=self.l1.teaching, weekday=2, period=3, start=time(11), end=time(11, 45))
        self.assertEqual(lesson.valid_from, timezone.localdate())
        admin = User.objects.create_superuser('boss', password='x')
        self.client.force_login(admin)
        self.client.post(f'/panel/jadval/{lesson.pk}/olib-tashlash/')
        lesson.refresh_from_db()
        self.assertFalse(lesson.active)
        self.assertEqual(lesson.valid_to, timezone.localdate() - timedelta(days=1))

    def test_page_and_excel(self):
        self.client.force_login(self.t1)                      # panelga kirish huquqi yo'q
        self.assertEqual(self.client.get('/panel/davomat-nazorati/').status_code, 403)
        self.mark(self.l2, MON)
        self.client.force_login(User.objects.create_superuser('boss', password='x'))
        r = self.client.get('/panel/davomat-nazorati/', {'dan': MON.isoformat(), 'gacha': MON.isoformat()})
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'Valiyev Ali')
        r = self.client.get('/panel/davomat-nazorati/', {'dan': MON.isoformat(), 'gacha': MON.isoformat(), 'export': 'xlsx'})
        self.assertEqual(r['Content-Type'], 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')
        r = self.client.get('/panel/', {'kunlik': 1})
        self.assertContains(r, '/panel/davomat-nazorati/')
