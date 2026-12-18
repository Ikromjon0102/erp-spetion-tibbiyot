"""Guruhlar sahifasi — jadval (18.12): faol o'quvchilar soni, ustoz, qidiruv, kunlar filtri."""
from datetime import time

from django.test import TestCase

from academics.models import Enrollment, Group, Subject, Teaching
from accounts.models import Student, User
from org.models import Branch, Organization


class GroupsTableTests(TestCase):
    def setUp(self):
        org = Organization.objects.create(name='Markaz', kind='center')
        self.br = Branch.objects.create(organization=org, name='Markaz')
        self.odd = Group.objects.create(name='SAT 1-3', branch=self.br, weekdays='024', start_time=time(13), lesson_minutes=120)
        self.even = Group.objects.create(name='IELTS 3-5', branch=self.br, weekdays='135', start_time=time(15), lesson_minutes=120)
        t = User.objects.create_user('yusuf', role='teacher', first_name='Yusufjon', last_name='Abduraxmonov')
        Teaching.objects.create(group=self.odd, subject=Subject.objects.create(name='SAT'), teacher=t)
        for i in range(3):
            Student.objects.create(user=User.objects.create_user(f'a{i}', role='student'), group=self.odd, branch=self.br)
        gone = Student.objects.create(user=User.objects.create_user('gone', role='student', is_active=False), branch=self.br)
        Enrollment.objects.create(student=gone, group=self.odd)              # chiqarilgan — sanalmaydi
        extra = Student.objects.create(user=User.objects.create_user('x', role='student'), group=self.even, branch=self.br)
        Enrollment.objects.create(student=extra, group=self.odd)            # qo'shimcha — sanaladi
        from .tests import make_staff
        lead = make_staff('rahbar', 'Filial rahbari')
        lead.branches.set([self.br])
        self.client.force_login(lead)

    def rows(self, **params):
        r = self.client.get('/panel/sinflar/', params)
        return {g.name: g for g in r.context['groups']}, r

    def test_counts_teacher_and_filters(self):
        rows, r = self.rows()
        self.assertEqual(rows['SAT 1-3'].n, 4)
        self.assertEqual(rows['SAT 1-3'].teachers, ['Yusufjon Abduraxmonov'])
        self.assertContains(r, 'Kunlar va vaqt')
        self.assertEqual(set(self.rows(q='yusuf')[0]), {'SAT 1-3'})
        self.assertEqual(set(self.rows(kun='juft')[0]), {'IELTS 3-5'})
