"""O'quv markaz: guruh jadvali naqshidan avtomatik darslar (academics/center_schedule.py)."""
from datetime import time

from django.contrib.messages import get_messages
from django.core.cache import cache
from django.test import TestCase, override_settings

from academics import center_schedule as cs
from academics.models import Course, Group, Lesson, Level, Subject, Teaching
from accounts.models import Student, User
from org.models import Branch, Organization, default_branch
from panel.models import AuditLog, Position, StaffProfile

FAST = override_settings(PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])


def teacher(name):
    return User.objects.create_user(username=name, password='x', role='teacher', first_name=name.title(), last_name='Ustoz')


@FAST
class CenterScheduleTests(TestCase):
    def setUp(self):
        cache.clear()
        self.school = default_branch()
        self.org = Organization.objects.create(name='Markaz', kind='center')
        self.br = Branch.objects.create(organization=self.org, name='IELTS zone')
        self.course = Course.objects.create(organization=self.org, name='Ingliz tili')
        self.beg = Level.objects.create(course=self.course, name='Beginner', order=1, monthly_price=295_000)
        self.t1, self.t2 = teacher('sardor'), teacher('aziz')
        self.t1.branches.set([self.br]); self.t2.branches.set([self.br])
        self.g = Group.objects.create(name='Beginner 4-6 M', branch=self.br, level=self.beg)
        self.teaching = Teaching.objects.create(group=self.g, subject=Subject.objects.create(name='Ingliz tili'), teacher=self.t1)

    def active(self, group=None):
        return list(Lesson.objects.filter(teaching__group=group or self.g, active=True).order_by('weekday')
                    .values_list('weekday', 'start', 'end', 'room'))

    def test_sync_creates_changes_and_retires_lessons(self):
        self.g.weekdays, self.g.start_time, self.g.lesson_minutes, self.g.room = '024', time(16), 90, '12'
        self.assertEqual(cs.sync_lessons(self.g)['created'], 3)
        self.assertEqual(self.active(), [(d, time(16), time(17, 30), '12') for d in (0, 2, 4)])
        self.assertEqual(cs.sync_lessons(self.g), {'created': 0, 'retired': 0, 'kept': 3, 'no_teaching': False})   # takror — o'zgarmaydi
        self.g.weekdays, self.g.lesson_minutes = '135', 120                                   # juft kunlar, 2 soat
        r = cs.sync_lessons(self.g)
        self.assertEqual((r['created'], r['retired']), (3, 3))
        self.assertEqual(self.active(), [(d, time(16), time(18), '12') for d in (1, 3, 5)])
        self.assertEqual(Lesson.objects.filter(teaching__group=self.g, active=False).count(), 3)   # tarix saqlanadi (o'chirilmaydi)
        self.g.weekdays, self.g.start_time = '', None
        self.assertEqual(cs.sync_lessons(self.g)['retired'], 3)
        self.assertEqual(self.active(), [])
        self.assertEqual(self.g.schedule_label, '')

    def test_labels(self):
        self.g.weekdays, self.g.start_time, self.g.lesson_minutes, self.g.room = '024', time(14), 90, '12-xona'
        self.assertEqual(self.g.schedule_label, 'Toq kunlar · 14:00–15:30 · 12-xona')
        self.assertEqual(cs.days_label('15'), 'Se, Sha')
        self.assertEqual(cs.pattern_of('012345'), 'daily')

    def test_school_group_untouched_and_no_teaching_flag(self):
        sg = Group.objects.create(name='5-A', branch=self.school, weekdays='024', start_time=time(9))
        self.assertEqual(cs.sync_lessons(sg)['created'], 0)
        g2 = Group.objects.create(name='Elementary', branch=self.br, weekdays='135', start_time=time(10))
        self.assertTrue(cs.sync_lessons(g2)['no_teaching'])

    def test_receipt_course_days_and_teacher_page_use_lessons(self):
        self.g.weekdays, self.g.start_time = '024', time(16)
        self.g.save(); cs.sync_lessons(self.g)
        from billing.views import receipt_extra
        s = Student.objects.create(user=User.objects.create_user(username='st', role='student'), group=self.g, branch=self.br)
        self.assertEqual(receipt_extra(s)['days'], 'Toq kunlar')
        # ikkinchi kurs (shu filialda) — chekda ikkala guruh ustozi va kunlari bilan (18.12)
        from academics.models import Enrollment
        g2 = Group.objects.create(name='Matematika', branch=self.br, weekdays='135', start_time=time(10))
        Enrollment.objects.create(student=s, group=g2)
        groups = receipt_extra(s)['groups']
        self.assertEqual([g['name'] for g in groups], [self.g.name, 'Matematika'])
        self.assertEqual(groups[0]['teachers'], receipt_extra(s)['teachers'])
        self.client.login(username='sardor', password='x')
        lessons = self.client.get('/ustoz/').context['school']['lessons']
        self.assertEqual(sorted(l['day'] for l in lessons if l['classKey'] == str(self.g.pk)), ['Ch', 'Du', 'Ju'])


@FAST
class GroupFormScheduleTests(TestCase):
    def setUp(self):
        cache.clear()
        self.school = default_branch()
        self.org = Organization.objects.create(name='Markaz', kind='center')
        self.br = Branch.objects.create(organization=self.org, name='Junior')
        self.course = Course.objects.create(organization=self.org, name='Junior')
        self.lvl = Level.objects.create(course=self.course, name='Junior', order=1, monthly_price=295_000)
        self.t1, self.t2 = teacher('nodira'), teacher('bobur')
        self.t1.branches.set([self.br]); self.t2.branches.set([self.br])
        owner = User.objects.create_user(username='egasi', password='x', role='staff')
        p = Position.objects.get(name='Maktab egasi')
        StaffProfile.objects.create(user=owner, position=p, perms=list(p.default_perms))
        owner.branches.set([self.school, self.br])
        self.client.login(username='egasi', password='x')

    def post(self, group, **extra):
        data = {'name': group.name, 'year': 2026, 'level': self.lvl.pk, 'lesson_minutes': 90, 'room': '', **extra}
        return self.client.post(f'/panel/sinflar/{group.pk}/', data)

    def test_teacher_and_schedule_from_form_create_lessons(self):
        g = Group.objects.create(name='Junior 1 1-3T', branch=self.br)
        page = self.client.get(f'/panel/sinflar/{g.pk}/')
        self.assertContains(page, 'Dars kunlari')
        r = self.post(g, teacher=self.t1.pk, days='even', start_time='13:00', lesson_minutes=120, room='3')
        self.assertEqual(r.status_code, 302)
        t = Teaching.objects.get(group=g)
        self.assertEqual((t.teacher, t.subject.name), (self.t1, 'Junior'))                 # fan — bosqich kursidan
        self.assertEqual(Lesson.objects.filter(teaching=t, active=True).count(), 3)
        log = AuditLog.objects.filter(verb="Sinfni o'zgartirdi").latest('pk')
        self.assertIn('Juft kunlar · 13:00–15:00 · 3', log.details['jadval'])
        self.assertEqual(log.details['ustoz']['yangi'], 'Nodira Ustoz')

    def test_teacher_clash_blocks_room_clash_warns(self):
        g1 = Group.objects.create(name='Junior A', branch=self.br)
        g2 = Group.objects.create(name='Junior B', branch=self.br)
        self.post(g1, teacher=self.t1.pk, days='odd', start_time='14:00', room='5')
        r = self.post(g2, teacher=self.t1.pk, days='odd', start_time='15:00')            # 14:00–15:30 bilan kesishadi
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'Ustozda shu vaqtda boshqa dars bor')
        r = self.post(g2, teacher=self.t2.pk, days='odd', start_time='15:00', room='5')   # boshqa ustoz, xona band
        self.assertEqual(r.status_code, 302)
        self.assertTrue(any('Xona shu vaqtda band' in str(m) for m in get_messages(r.wsgi_request)))

    def test_custom_days_need_a_day_and_time(self):
        g = Group.objects.create(name='Junior C', branch=self.br)
        self.assertContains(self.post(g, teacher=self.t1.pk, days='custom', start_time='09:00'), 'Kamida bitta kunni belgilang')
        self.assertContains(self.post(g, teacher=self.t1.pk, days='odd'), 'Dars boshlanish vaqtini kiriting')
        r = self.post(g, teacher=self.t1.pk, days='custom', custom_days=['1', '4'], start_time='09:00')
        self.assertEqual(r.status_code, 302)
        g.refresh_from_db()
        self.assertEqual(g.weekdays, '14')

    def test_school_group_form_has_no_schedule_fields(self):
        sg = Group.objects.create(name='5-A', branch=self.school)
        page = self.client.get(f'/panel/sinflar/{sg.pk}/')
        self.assertNotContains(page, 'Dars kunlari')
        self.assertNotContains(page, 'name="teacher"')
