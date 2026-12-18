"""«Mening sinfim» (18.12): sinf rahbari o'z sinfini, markaz ustozi o'z guruhini telefonlari bilan ko'radi; boshqasi — yo'q."""
from django.test import TestCase, override_settings

from academics.models import Group, Lesson, Subject, Teaching
from accounts.models import Student, User
from journal.models import Attendance, Grade
from org.models import Branch, Organization

FAST = override_settings(PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])


@FAST
class ClassPageTests(TestCase):
    def setUp(self):
        school = Organization.objects.create(name='Maktab', kind='school')
        self.sb = Branch.objects.create(organization=school, name='Asosiy')
        self.head = User.objects.create_user('head', password='x', role='teacher')
        self.other = User.objects.create_user('other', password='x', role='teacher')
        self.cls = Group.objects.create(name='5-A', branch=self.sb, class_teacher=self.head)
        t = Teaching.objects.create(group=self.cls, subject=Subject.objects.create(name='Matematika'), teacher=self.other)
        lesson = Lesson.objects.create(teaching=t, weekday=0, start='09:00', end='09:45')
        self.kids = []
        for i, phone in enumerate(['901112233', '']):
            u = User.objects.create_user(f'k{i}', role='student', first_name=f'Bola{i}', last_name='Test')
            s = Student.objects.create(user=u, group=self.cls, branch=self.sb)
            if phone:
                s.parents.add(User.objects.create_user(f'p{i}', role='parent', phone=phone))
            self.kids.append(s)
        from django.utils import timezone
        today = timezone.localdate()
        for st in ('absent', 'absent', 'absent'):
            Attendance.objects.create(student=self.kids[1], lesson=lesson, date=today.replace(day=1 + len(Attendance.objects.all())), status=st)
        Grade.objects.create(student=self.kids[0], teaching=t, score=5, date=today)
        center = Organization.objects.create(name='Markaz', kind='center')
        self.cg = Group.objects.create(name='SAT', branch=Branch.objects.create(organization=center, name='Markaz'))
        Teaching.objects.create(group=self.cg, subject=Subject.objects.create(name='SAT'), teacher=self.other)

    def test_homeroom_sees_class_with_phones_and_flags(self):
        self.client.login(username='head', password='x')
        r = self.client.get(f'/ustoz/sinf/{self.cls.pk}/')
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, '901112233')
        rows = {x['s'].pk: x for x in r.context['rows']}
        self.assertTrue(rows[self.kids[1].pk]['flag'])
        self.assertEqual(rows[self.kids[0].pk]['avg'], 5)
        self.assertContains(self.client.get('/ustoz/'), 'Mening sinfim')
        self.assertEqual(self.client.get(f'/ustoz/sinf/{self.cg.pk}/').status_code, 404)    # boshqa guruh

    def test_subject_teacher_not_homeroom_but_center_teacher_sees_group(self):
        self.client.login(username='other', password='x')
        self.assertEqual(self.client.get(f'/ustoz/sinf/{self.cls.pk}/').status_code, 404)  # maktabda faqat sinf rahbari
        self.assertEqual(self.client.get(f'/ustoz/sinf/{self.cg.pk}/').status_code, 200)

    def test_panel_form_sets_class_teacher(self):
        boss = User.objects.create_superuser('boss', password='x')
        self.head.branches.add(self.sb)
        self.client.force_login(boss)
        r = self.client.get(f'/panel/sinflar/{self.cls.pk}/')
        self.assertContains(r, 'Sinf rahbari')
        self.client.post(f'/panel/sinflar/{self.cls.pk}/', {'name': '5-A', 'year': 2026, 'class_teacher': self.other.pk})
        self.cls.refresh_from_db()
        self.assertEqual(self.cls.class_teacher, self.other)
