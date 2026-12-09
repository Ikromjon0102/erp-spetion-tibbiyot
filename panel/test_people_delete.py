"""Ustoz/xodimni o'chirish, nofaol qilish va filialdan olish: hisob, tarix himoyasi va terminaldan olib tashlash (2026-12-08)."""
from datetime import timedelta
from unittest import mock

from django.core.files.base import ContentFile
from django.test import override_settings
from django.urls import reverse
from django.utils import timezone

from academics.models import Subject, Teaching
from access import face_queue
from access.hikvision import DeviceError
from access.models import AccessAlias, AccessEvent, Device, FaceRemoval, FaceSync, FaceTask
from access.test_face_queue import FakeTerminal, QueueBase
from accounts.face_ids import next_teacher_id
from accounts.models import User
from panel.models import AuditLog, Position, StaffProfile


class Terminal(FakeTerminal):
    removed, remove_errors = [], []

    def delete_user(self, emp):
        err = Terminal.remove_errors.pop(0) if Terminal.remove_errors else ''
        if err:
            raise DeviceError(err)
        Terminal.removed.append((self.device.name, emp))


@override_settings(FACE_SYNC_BACKGROUND=False)
class DeleteBase(QueueBase):
    def setUp(self):
        super().setUp()
        Terminal.removed, Terminal.remove_errors = [], []
        p = mock.patch('access.face_queue.client_for', Terminal)
        p.start()
        self.addCleanup(p.stop)
        self.d3 = Device.objects.create(name='Uchinchi', direction='in', branch=self.other, gateway_id='dev-3')
        self.boss = User.objects.create_superuser('boss', password='x')
        self.client.force_login(self.boss)
        self.t = self.person('ustoz', '7001', User.Role.TEACHER, [self.br])

    def person(self, name, face, role, branches):
        u = User.objects.create_user(name, first_name=name.title(), last_name='Sinovchi', role=role, access_id=face)
        u.photo.save(f'{name}.jpg', ContentFile(b'img-' + name.encode()), save=True)
        u.branches.set(branches)
        for d in Device.objects.filter(branch__in=branches).exclude(gateway_id=''):
            self.synced(d, u)
        return u

    def post(self, name, pk, **data):
        return self.client.post(reverse(f'panel:{name}', args=[pk]), data)


class TeacherTests(DeleteBase):
    def test_active_teacher_is_not_deleted(self):
        self.post('teacher_delete', self.t.pk)
        self.assertTrue(User.objects.filter(pk=self.t.pk).exists())
        self.assertFalse(FaceRemoval.objects.exists())

    def test_deactivate_removes_face_and_reactivate_sends_it_back(self):
        self.post('teacher_toggle', self.t.pk)
        self.assertEqual(FaceRemoval.objects.count(), 2)
        self.run_queue()
        self.assertEqual(sorted(Terminal.removed), [('Chiqish', '7001'), ('Kirish', '7001')])
        self.assertFalse(FaceSync.objects.filter(user=self.t).exists())
        self.post('teacher_toggle', self.t.pk)
        self.assertEqual(FaceTask.objects.filter(user=self.t).count(), 2)

    def test_delete_inactive_teacher(self):
        User.objects.filter(pk=self.t.pk).update(is_active=False)
        self.assertContains(self.client.get(reverse('panel:teacher', args=[self.t.pk])), "Butunlay o'chirish")
        r = self.post('teacher_delete', self.t.pk)
        self.assertRedirects(r, reverse('panel:teachers'), fetch_redirect_response=False)
        self.assertFalse(User.objects.filter(pk=self.t.pk).exists())
        self.run_queue()
        self.assertEqual(sorted(Terminal.removed), [('Chiqish', '7001'), ('Kirish', '7001')])
        self.assertFalse(FaceRemoval.objects.exists())
        self.assertTrue(AuditLog.objects.filter(verb="Ustozni butunlay o'chirdi").exists())

    def test_teacher_with_history_stays(self):
        User.objects.filter(pk=self.t.pk).update(is_active=False)
        Teaching.objects.create(teacher=self.t, subject=Subject.objects.create(name='Sinov fani'), group=self.g)
        self.assertNotContains(self.client.get(reverse('panel:teacher', args=[self.t.pk])), reverse('panel:teacher_delete', args=[self.t.pk]))
        self.post('teacher_delete', self.t.pk)
        self.assertTrue(User.objects.filter(pk=self.t.pk).exists())

    def test_staff_of_one_branch_cannot_delete_teacher_who_also_works_elsewhere(self):
        self.t.branches.add(self.other)
        User.objects.filter(pk=self.t.pk).update(is_active=False)
        admin = User.objects.create_user('admin1', role=User.Role.STAFF)
        admin.branches.set([self.br])
        StaffProfile.objects.create(user=admin, position=Position.objects.create(name='Admin-sinov'), perms=['teachers.view', 'teachers.change'])
        self.client.force_login(admin)
        self.post('teacher_delete', self.t.pk)
        self.assertTrue(User.objects.filter(pk=self.t.pk).exists())

    def test_leaving_one_branch_removes_only_there(self):
        both = self.person('ikki', '7002', User.Role.TEACHER, [self.br, self.other])
        self.post('teacher_branches', both.pk, branch=[self.br.pk])
        self.run_queue()
        self.assertEqual(Terminal.removed, [('Uchinchi', '7002')])

    def test_photo_delete_removes_face(self):
        self.post('teacher_photo_delete', self.t.pk)
        self.run_queue()
        self.assertEqual(len(Terminal.removed), 2)

    def test_student_photo_delete_removes_face(self):
        for d in (self.d1, self.d2):
            self.synced(d, self.a)
        self.post('student_photo_delete', self.a.student.pk)
        self.run_queue()
        self.assertEqual(sorted(Terminal.removed), [('Chiqish', '9001'), ('Kirish', '9001')])
        self.assertFalse(FaceSync.objects.filter(user=self.a).exists())
        self.assertFalse(FaceRemoval.objects.exists())


class QueueTests(DeleteBase):
    def off(self):
        User.objects.filter(pk=self.t.pk).update(is_active=False)
        self.t.refresh_from_db()
        return face_queue.release(self.t)

    def test_offline_terminal_is_retried_after_account_is_gone(self):
        Terminal.remove_errors = ["Qurilmaga ulanib bo'lmadi: offline"] * 2
        face_queue.release(self.t, gone=True)
        self.t.delete()
        self.run_queue()
        self.assertEqual(FaceRemoval.objects.exclude(error='').count(), 2)
        FaceRemoval.objects.update(next_at=timezone.now())
        self.run_queue()
        self.assertEqual(len(Terminal.removed), 2)

    def test_missing_on_terminal_counts_as_done(self):
        Terminal.remove_errors = ["Foydalanuvchini o'chirish: employeeNoNotExist (HTTP 400)"]
        self.off()
        self.run_queue()
        self.assertFalse(FaceRemoval.objects.exists())

    def test_person_who_came_back_is_not_removed(self):
        self.off()
        User.objects.filter(pk=self.t.pk).update(is_active=True)
        self.run_queue()
        self.assertEqual(Terminal.removed, [])
        self.assertEqual(FaceSync.objects.filter(user=self.t, ok=True).count(), 2)

    def test_number_now_used_by_another_person_is_not_removed(self):
        face_queue.release(self.t, gone=True)
        self.t.delete()
        self.person('yangi', '7001', User.Role.TEACHER, [self.br])
        self.run_queue()
        self.assertEqual(Terminal.removed, [])

    def test_old_terminal_number_is_removed_too(self):
        AccessAlias.objects.create(employee_no='27001', access_id='7001')
        self.off()
        self.run_queue()
        self.assertEqual({n for _, n in Terminal.removed}, {'7001', '27001'})

    def test_gives_up_after_a_month(self):
        Terminal.remove_errors = ["Qurilmaga ulanib bo'lmadi"] * 2
        self.off()
        FaceRemoval.objects.update(created_at=timezone.now() - timedelta(days=31))
        self.run_queue()
        self.assertFalse(FaceRemoval.objects.exists())

    def test_nobody_else_is_touched(self):
        self.off()
        self.assertEqual(set(FaceRemoval.objects.values_list('employee_no', flat=True)), {'7001'})

    def test_scanned_number_of_deleted_person_is_not_given_again(self):
        AccessEvent.objects.create(device=self.d1, employee_no='7001', direction='in', occurred_at=timezone.now())
        self.t.delete()
        self.assertEqual(next_teacher_id(), '7002')


class StaffTests(DeleteBase):
    def setUp(self):
        super().setUp()
        self.s = self.person('xodim', '8001', User.Role.STAFF, [self.br])
        self.p = StaffProfile.objects.create(user=self.s, position=Position.objects.create(name='Oshpaz-sinov'))

    def test_staff_without_history_is_deleted(self):
        self.assertContains(self.client.get(reverse('panel:staff_detail', args=[self.p.pk])), "Xodimni o'chirish")
        self.post('staff_remove', self.p.pk)
        self.assertFalse(User.objects.filter(pk=self.s.pk).exists())
        self.run_queue()
        self.assertEqual(sorted(Terminal.removed), [('Chiqish', '8001'), ('Kirish', '8001')])

    def test_staff_with_history_is_kept_inactive(self):
        with mock.patch('panel.people_delete.history', return_value=['oylik hisoblari']):
            self.post('staff_remove', self.p.pk)
        self.s.refresh_from_db()
        self.assertFalse(self.s.is_active)
        self.assertFalse(StaffProfile.objects.filter(pk=self.p.pk).exists())
        self.assertEqual(FaceRemoval.objects.count(), 2)

    def test_teacher_with_panel_access_only_loses_the_panel(self):
        p = StaffProfile.objects.create(user=self.t, position=self.p.position)
        self.post('staff_remove', p.pk)
        self.t.refresh_from_db()
        self.assertTrue(self.t.is_active)
        self.assertFalse(FaceRemoval.objects.exists())
