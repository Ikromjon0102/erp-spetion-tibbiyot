"""Maktab imtihonlari (2026-12-12): imtihon kunlari, ustoz kiritishi (o'z sinf/fanlari, dushanba 17:00), tasdiqlash, ota-ona ko'rinishi."""
from datetime import date, datetime, timedelta
from unittest import mock

from django.core.management import call_command
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from academics.models import Group, Subject, Teaching
from accounts.models import Student, User
from exams import services
from exams.models import ExamDay, ExamResult, ExamSheet
from org.models import Branch, Organization
from panel.models import Position, StaffProfile

FAST = override_settings(PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])
SAT = date(2026, 12, 12)


def at(d, h, m=0):
    return timezone.make_aware(datetime(d.year, d.month, d.day, h, m))


@FAST
class ExamTests(TestCase):
    def setUp(self):
        call_command('create_orgs', verbosity=0)
        self.school = Organization.objects.get(name='Asosiy maktab')
        self.center = Organization.objects.get(name="O'quv markaz")
        self.branch = Branch.objects.get(organization=self.school)
        mk = lambda u, role, **kw: User.objects.create_user(u, password='x', role=role, **kw)
        self.t = mk('t1', 'teacher', first_name='Nilufar', last_name='Karimova')
        self.other = mk('t2', 'teacher', first_name='Boshqa', last_name='Ustoz')
        self.math, self.eng = Subject.objects.create(name='Matematika'), Subject.objects.create(name='Ingliz tili')
        self.g7 = Group.objects.create(name='7-A', branch=self.branch)
        self.g8 = Group.objects.create(name='8-B', branch=self.branch)
        Teaching.objects.create(teacher=self.t, subject=self.math, group=self.g7)
        Teaching.objects.create(teacher=self.other, subject=self.eng, group=self.g7)
        Teaching.objects.create(teacher=self.other, subject=self.math, group=self.g8)
        self.kids = [Student.objects.create(user=mk(f'k{i}', 'student', first_name=f'Bola{i}', last_name='Aliyev'), group=self.g7) for i in range(3)]
        self.parent = mk('p1', 'parent', first_name='Ota')
        self.kids[0].parents.add(self.parent)
        zam = Position.objects.get(name="Zam (o'quv ishlari)")
        self.zavuch = mk('z1', 'staff', first_name='Zavuch')
        StaffProfile.objects.create(user=self.zavuch, position=zam, perms=list(zam.default_perms))
        self.zavuch.branches.set([self.branch])

    def open_day(self):
        return services.ensure_day(self.school, SAT)

    def post_sheet(self, day, data, group=None, subject=None, now=None):
        self.client.force_login(self.t)
        url = reverse('journal:exam_sheet', args=[day.pk, (group or self.g7).pk, (subject or self.math).pk])
        with mock.patch('django.utils.timezone.now', return_value=now or at(SAT, 14)):
            return self.client.post(url, data)

    # ---------------------------------------------------------------- kunlar

    def test_schedule_every_second_saturday(self):
        self.assertIsNone(services.last_scheduled(SAT - timedelta(days=1)))
        self.assertEqual(services.last_scheduled(SAT + timedelta(days=13)), SAT)
        self.assertEqual(services.last_scheduled(SAT + timedelta(days=14)), SAT + timedelta(days=14))
        day = self.open_day()
        self.assertEqual(timezone.localtime(day.deadline), at(SAT + timedelta(days=2), 17))      # dushanba 17:00
        self.assertIsNone(services.ensure_day(self.center, SAT))                                  # faqat maktab
        day.cancelled = True
        day.save()
        self.assertTrue(services.ensure_day(self.school, SAT).cancelled)                          # bekor qilingan qayta ochilmaydi

    # ---------------------------------------------------------------- ustoz

    def test_teacher_enters_own_class_until_monday_17(self):
        day = self.open_day()
        self.client.force_login(self.t)
        with mock.patch('django.utils.timezone.now', return_value=at(SAT, 14)):
            home = self.client.get(reverse('journal:teacher_home'))
            self.assertTrue(home.context['exam_open'])
            page = self.client.get(reverse('journal:exam_home'))
        self.assertContains(page, '7-A')
        self.assertNotContains(page, '8-B')                         # boshqa ustozning sinfi
        a, b, c = self.kids
        r = self.post_sheet(day, {'questions': '30', f'c_{a.pk}': '24', f'a_{b.pk}': 'on'})
        self.assertRedirects(r, reverse('journal:exam_home'), fetch_redirect_response=False)
        sheet = ExamSheet.objects.get(day=day, group=self.g7, subject=self.math)
        self.assertEqual(sheet.questions, 30)
        self.assertEqual({x.student_id: (x.correct, x.absent) for x in sheet.results.all()}, {a.pk: (24, False), b.pk: (None, True)})
        self.assertEqual(sheet.results.get(student=a).percent, 80)
        # ko'p yozilsa — xato, hech narsa o'zgarmaydi
        r = self.post_sheet(day, {'questions': '30', f'c_{a.pk}': '31'})
        self.assertContains(r, "savollar sonidan")
        self.assertEqual(sheet.results.get(student=a).correct, 24)
        # muddatdan keyin — o'zgarmaydi
        self.post_sheet(day, {'questions': '30', f'c_{a.pk}': '10'}, now=at(SAT + timedelta(days=2), 17, 1))
        self.assertEqual(sheet.results.get(student=a).correct, 24)

    def test_teacher_cannot_enter_other_teachers_subject(self):
        day = self.open_day()
        r = self.post_sheet(day, {'questions': '10'}, subject=self.eng)
        self.assertEqual(r.status_code, 404)
        self.assertFalse(ExamSheet.objects.exists())

    def test_teacher_deletes_sheet(self):
        day = self.open_day()
        self.post_sheet(day, {'questions': '10', f'c_{self.kids[0].pk}': '5'})
        self.post_sheet(day, {'action': 'delete'})
        self.assertFalse(ExamSheet.objects.exists())

    # ---------------------------------------------------------------- tasdiqlash va ota-ona

    def test_parent_sees_only_after_approval(self):
        day = self.open_day()
        a, b, c = self.kids
        self.post_sheet(day, {'questions': '30', f'c_{a.pk}': '24', f'c_{b.pk}': '12', f'a_{c.pk}': 'on'})
        self.client.force_login(self.parent)
        page = self.client.get(reverse('student_detail', args=[a.pk]))
        self.assertIsNone(page.context['exam_latest'])
        self.assertIsNone(self.client.get(reverse('student_exam', args=[a.pk])).json()['data'])

        self.client.force_login(self.zavuch)
        url = f"{reverse('panel:exams')}?org={self.school.pk}"
        self.assertContains(self.client.get(url), '7-A')
        self.client.post(reverse('panel:exams'), {'org': self.school.pk, 'kun': day.pk, 'action': 'approve'})
        day.refresh_from_db()
        self.assertTrue(day.approved)
        xl = self.client.get(url + f'&kun={day.pk}&export=xlsx')
        self.assertEqual(xl['Content-Type'], 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')

        self.client.force_login(self.parent)
        page = self.client.get(reverse('student_detail', args=[a.pk]))
        self.assertEqual(page.context['exam_latest']['rows'][0]['correct'], 24)
        self.assertContains(page, '24/30')
        data = self.client.get(reverse('student_exam', args=[a.pk])).json()['data']
        self.assertEqual(data['points'][0]['percent'], 80)
        self.assertEqual(data['points'][0]['class_percent'], 60)                  # (80 + 40) / 2, kelmagan hisobga olinmaydi
        self.assertEqual(data['overall']['exams_count'], 1)

    def test_approve_needs_permission_and_results(self):
        day = self.open_day()
        self.client.force_login(self.zavuch)
        self.client.post(reverse('panel:exams'), {'org': self.school.pk, 'kun': day.pk, 'action': 'approve'})
        day.refresh_from_db()
        self.assertFalse(day.approved)                                            # natija yo'q
        sp = self.zavuch.staff_profile if hasattr(self.zavuch, 'staff_profile') else StaffProfile.objects.get(user=self.zavuch)
        sp.perms = ['exams.view']
        sp.save()
        ExamSheet.objects.create(day=day, group=self.g7, subject=self.math, questions=5)
        r = self.client.post(reverse('panel:exams'), {'org': self.school.pk, 'kun': day.pk, 'action': 'approve'})
        self.assertEqual(r.status_code, 404)
        day.refresh_from_db()
        self.assertFalse(day.approved)

    def test_deadline_extension_reopens_entry(self):
        day = self.open_day()
        self.client.force_login(self.zavuch)
        self.client.post(reverse('panel:exams'), {'org': self.school.pk, 'kun': day.pk, 'action': 'deadline', 'deadline': '2026-12-16T17:00'})
        day.refresh_from_db()
        self.assertEqual(timezone.localtime(day.deadline), at(date(2026, 12, 16), 17))
        self.post_sheet(day, {'questions': '10', f'c_{self.kids[0].pk}': '7'}, now=at(date(2026, 12, 15), 10))
        self.assertEqual(ExamResult.objects.get().correct, 7)

    def test_dynamics_merges_with_platform_data(self):
        base = {'points': [{'date': '2026-11-20', 'subject_name': 'Matematika', 'exam_title': 'Online', 'percent': 50, 'class_percent': None}],
                'quarters': [{'number': 1, 'percent': 50}], 'school_year_start': 2026}
        pts = [{'date': '2026-12-12', 'subject_name': 'Matematika', 'exam_title': 'Qog\'oz', 'percent': 80, 'class_percent': 60}]
        out = services.dynamics(pts, base)
        self.assertEqual([p['percent'] for p in out['points']], [50, 80])
        self.assertEqual(out['subjects'][0]['delta'], 30)
        self.assertEqual(out['quarters'], base['quarters'])
        self.assertIs(services.dynamics([], base), base)
