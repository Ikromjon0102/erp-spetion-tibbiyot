from unittest import mock

from django.core.cache import cache
from django.test import TestCase, override_settings

from academics.models import Group
from accounts.models import Student, User
from billing.reports import real_students

from .tests import make_staff

FAST = override_settings(PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])


@FAST
class StudentLeaveTests(TestCase):
    def setUp(self):
        cache.clear()
        make_staff('dir', 'Direktor')
        self.client.login(username='dir', password='x')
        self.g = Group.objects.create(name='6-Sinf', year=2026)
        u = User.objects.create(username='kid', first_name='Vali', last_name='Aliyev', role='student')
        self.s = Student.objects.create(user=u, group=self.g)
        self.parent = User.objects.create(username='par', role='parent')
        self.s.parents.add(self.parent)
        self.patch = mock.patch('panel.views_students.sync_in_background')
        self.sync = self.patch.start()
        self.addCleanup(self.patch.stop)

    def test_leave_hides_student_keeps_data_and_syncs(self):
        r = self.client.post(f'/panel/oquvchilar/{self.s.pk}/chiqarish/')
        self.assertEqual(r.status_code, 302)
        self.s.refresh_from_db(); self.s.user.refresh_from_db()
        self.assertTrue(self.s.has_left)
        self.assertFalse(self.s.user.is_active)
        self.assertIsNone(self.s.group_id)
        self.assertEqual(self.s.left_group_name, '6-Sinf')
        self.assertNotIn(self.s, real_students())
        self.assertEqual(self.client.get('/panel/oquvchilar/').context['rows'].__len__(), 0)
        self.assertEqual(len(self.client.get('/panel/oquvchilar/?holat=chiqqan').context['rows']), 1)
        self.assertEqual(self.parent.children.filter(user__is_active=True).count(), 0)
        self.sync.assert_called()

    def test_restore_returns_to_class(self):
        self.s.leave()
        self.client.post(f'/panel/oquvchilar/{self.s.pk}/qaytarish/')
        self.s.refresh_from_db(); self.s.user.refresh_from_db()
        self.assertFalse(self.s.has_left)
        self.assertTrue(self.s.user.is_active)
        self.assertEqual(self.s.group, self.g)

    def test_delete_requires_leave_first_then_removes_only_student(self):
        self.client.post(f'/panel/oquvchilar/{self.s.pk}/ochirish/')
        self.assertTrue(Student.objects.filter(pk=self.s.pk).exists())          # chiqarilmagan: o'chirilmaydi
        self.s.leave()
        self.client.post(f'/panel/oquvchilar/{self.s.pk}/ochirish/')
        self.assertFalse(Student.objects.filter(pk=self.s.pk).exists())
        self.assertFalse(User.objects.filter(username='kid').exists())
        self.assertTrue(User.objects.filter(username='par').exists())           # ota-ona hisobi qoladi

    def test_detail_page_of_left_student_shows_actions(self):
        self.s.leave()
        html = self.client.get(f'/panel/oquvchilar/{self.s.pk}/').content.decode()
        self.assertIn('Butunlay o', html)
        self.assertIn('Qaytarish', html)


@FAST
class LeaveTimeSettingTests(TestCase):
    def setUp(self):
        cache.clear()
        make_staff('dir', 'Direktor')
        self.client.login(username='dir', password='x')

    def test_change_from_panel(self):
        from datetime import time
        from access.models import leave_from
        self.assertContains(self.client.get('/panel/qurilmalar/'), 'name="leave_from"')
        self.client.post('/panel/qurilmalar/chiqish-vaqti/', {'leave_from': '15:30'})
        self.assertEqual(leave_from(), time(15, 30))
        self.client.post('/panel/qurilmalar/chiqish-vaqti/', {'leave_from': 'xato'})
        self.assertEqual(leave_from(), time(15, 30))


@FAST
class ParentInitialPasswordTests(TestCase):
    def setUp(self):
        cache.clear()
        make_staff('dir', 'Direktor')
        self.client.login(username='dir', password='x')

    def test_new_parent_gets_last_four_digits_and_can_log_in(self):
        r = self.client.post('/panel/ota-onalar/yangi/', {'last_name': 'Test', 'first_name': 'Ota', 'phone': '999797367'}, follow=True)
        parent = User.objects.get(phone_digits='998999797367')
        self.assertTrue(parent.must_change_password)
        self.assertTrue(parent.check_password('7367'))
        self.assertIn("boshlang'ich parol: 7367", ' '.join(str(m) for m in r.context['messages']))
        self.client.logout()
        self.assertEqual(self.client.post('/login/', {'username': '999797367', 'password': '7367'}).status_code, 302)


@FAST
class LeaveKeepsOtherGroupTests(TestCase):
    """18.12: boshqa filialdagi guruhda ham o'qiydigan o'quvchini «chiqarish» butunlay chiqarib yubormaydi."""
    def setUp(self):
        from org.models import Branch, Organization
        org = Organization.objects.create(name='Markaz', kind='center')
        self.zone = Branch.objects.create(organization=org, name='Zone')
        self.markaz = Branch.objects.create(organization=org, name='Markaz')
        self.wrong = Group.objects.create(name='SAT Zone', branch=self.zone, monthly_price=499000)
        self.sat = Group.objects.create(name='SAT 1-3', branch=self.markaz, monthly_price=295000)
        u = User.objects.create(username='kid2', first_name='Ali', last_name='Test', role='student')
        self.s = Student.objects.create(user=u, group=self.wrong, branch=self.zone)
        from academics.models import Enrollment
        self.e = Enrollment.objects.create(student=self.s, group=self.sat)
        self.client.force_login(User.objects.create_superuser('boss', password='x'))
        p = mock.patch('panel.views_students.sync_in_background')
        p.start()
        self.addCleanup(p.stop)

    def test_other_group_becomes_main(self):
        r = self.client.get(f'/panel/oquvchilar/{self.s.pk}/')
        self.assertContains(r, 'faqat asosiy guruhdan chiqadi')
        self.client.post(f'/panel/oquvchilar/{self.s.pk}/chiqarish/')
        self.s.refresh_from_db()
        self.e.refresh_from_db()
        self.assertTrue(self.s.user.is_active)
        self.assertEqual((self.s.group, self.s.branch), (self.sat, self.markaz))
        self.assertIsNotNone(self.e.left_on)
        # ikkinchi marta — endi butunlay chiqadi
        self.client.post(f'/panel/oquvchilar/{self.s.pk}/chiqarish/')
        self.s.refresh_from_db()
        self.assertTrue(self.s.has_left)
