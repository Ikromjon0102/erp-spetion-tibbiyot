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


class GroupsMoneyTests(TestCase):
    """Guruh va ustoz bo'yicha oy puli; boshqa filial kassasidagi to'lov o'sha filial guruhiga (oylik bilan bir xil)."""
    def setUp(self):
        from datetime import date
        from billing.models import Charge, Payment
        org = Organization.objects.create(name='Markaz', kind='center')
        self.markaz = Branch.objects.create(organization=org, name='Markaz')
        self.zone = Branch.objects.create(organization=org, name='Zone')
        self.sat = Group.objects.create(name='SAT', branch=self.markaz)
        self.ielts = Group.objects.create(name='IELTS', branch=self.zone)
        self.t = User.objects.create_user('yusuf', role='teacher', first_name='Yusufjon', last_name='A')
        Teaching.objects.create(group=self.sat, subject=Subject.objects.create(name='SAT'), teacher=self.t)
        self.m = date.today().replace(day=1)
        a = Student.objects.create(user=User.objects.create_user('a', role='student'), group=self.sat, branch=self.markaz)
        b = Student.objects.create(user=User.objects.create_user('b', role='student'), group=self.sat, branch=self.markaz)
        # c — Zone'da asosiy, Markazda SAT ga qo'shimcha; SAT uchun Markaz kassasiga to'ladi
        c = Student.objects.create(user=User.objects.create_user('c', role='student'), group=self.ielts, branch=self.zone)
        Enrollment.objects.create(student=c, group=self.sat)
        for s, amount, grp in ((a, 300000, None), (b, 300000, None), (c, 500000, None), (c, 300000, self.sat)):
            Charge.objects.create(student=s, month=self.m, base_price=amount, amount=amount, group=grp)
        Payment.objects.create(student=a, amount=300000)
        Payment.objects.create(student=c, amount=300000, branch=self.markaz)
        Payment.objects.create(student=c, amount=500000, branch=self.zone)    # Zone guruhi uchun — SAT ga tushmaydi
        self.client.force_login(User.objects.create_superuser('boss', password='x'))

    def test_group_and_teacher_money_and_payroll(self):
        from billing.group_money import group_money, teacher_money
        money = group_money([self.sat.pk, self.ielts.pk], self.m)
        sat = money[self.sat.pk]
        self.assertEqual((sat['members'], sat['paid'], sat['expected'], sat['collected']), (3, 2, 900000, 600000))
        self.assertEqual(money[self.ielts.pk]['collected'], 500000)
        t = teacher_money([self.sat.pk], money)[0]
        self.assertEqual((t['students'], t['paid'], t['collected']), (3, 2, 600000))
        from finance.payroll import percent_base
        self.assertEqual(percent_base(self.t, self.markaz, self.m), (600000, 2))


class SchoolNoTeacherMoneyTests(TestCase):
    """Maktabda «Ustozlar bo'yicha» yo'q (qat'iy oylik), sinf bo'yicha to'lovlar qoladi."""
    def test_school(self):
        org = Organization.objects.create(name='Maktab', kind='school')
        br = Branch.objects.create(organization=org, name='Asosiy')
        g = Group.objects.create(name='5-A', branch=br)
        Teaching.objects.create(group=g, subject=Subject.objects.create(name='Matematika'),
                                teacher=User.objects.create_user('t', role='teacher', first_name='Ali'))
        from .tests import make_staff
        boss = make_staff('dir', 'Direktor')
        boss.branches.set([br])
        self.client.force_login(boss)
        r = self.client.get('/panel/sinflar/')
        self.assertEqual(r.context['teachers_money'], [])
        self.assertNotContains(r, "Ustozlar bo'yicha")
        self.assertContains(r, "Yig'ildi")
