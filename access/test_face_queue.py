"""Gateway'dagi terminallarga rasm yuborish navbati va paneldagi «tanlab yuborish» (2026-12-07). Terminalga chaqiruvlar soxta."""
import shutil
import tempfile
from datetime import timedelta
from io import BytesIO, StringIO
from unittest import mock

from django.core.cache import cache
from django.core.files.base import ContentFile
from django.core.files.uploadedfile import SimpleUploadedFile
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.utils import timezone
from PIL import Image

from academics.models import Group
from access import face_queue, sync
from access.face_status import current_digest
from access.hikvision import DeviceError
from access.models import Device, FaceSync, FaceTask
from accounts.models import Student, User
from org.models import Branch, Organization

MEDIA = tempfile.mkdtemp()


class FakeTerminal:
    calls, errors = [], []      # errors: navbatdagi set_face xatolari ('' — xatosiz)

    def __init__(self, device):
        self.device = device

    def upsert_user(self, emp, name):
        pass

    def set_face(self, emp, jpeg):
        FakeTerminal.calls.append((self.device.name, emp))
        err = FakeTerminal.errors.pop(0) if FakeTerminal.errors else ''
        if err:
            raise DeviceError(err)

    def delete_user(self, emp):
        raise AssertionError("navbat hech kimni o'chirmasligi kerak")


def jpeg():
    b = BytesIO()
    Image.new('RGB', (400, 400), (90, 120, 150)).save(b, 'JPEG')
    return b.getvalue()


@override_settings(MEDIA_ROOT=MEDIA, HIKGW_PASS='sinov')
class QueueBase(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA, ignore_errors=True)

    def setUp(self):
        cache.clear()
        FakeTerminal.calls, FakeTerminal.errors = [], []
        for target, value in (('access.face_queue.client_for', FakeTerminal), ('access.face_queue.online_map', lambda: {'dev-1': True})):
            p = mock.patch(target, value)
            p.start()
            self.addCleanup(p.stop)
        org = Organization.objects.create(name='Sinov maktabi', kind='school')
        self.br = Branch.objects.create(organization=org, name='Asosiy')
        self.other = Branch.objects.create(organization=org, name='Boshqa')
        self.d1 = Device.objects.create(name='Kirish', direction='in', branch=self.br, host='10.0.0.1', gateway_id='dev-1')
        self.d2 = Device.objects.create(name='Chiqish', direction='out', branch=self.br, gateway_id='dev-2')
        self.plain = Device.objects.create(name='Ulanmagan', direction='in', branch=self.other)
        self.g = Group.objects.create(name='5-A', branch=self.br)
        self.a, self.b = self.kid('a', '9001'), self.kid('b', '9002')

    def kid(self, name, face, branch=None):
        u = User.objects.create_user(f'st_{name}', first_name=name.upper(), last_name='Test', role=User.Role.STUDENT)
        u.photo.save(f'{name}.jpg', ContentFile(b'img-' + name.encode()), save=True)
        g = self.g if branch is None else Group.objects.create(name=f'g-{name}', branch=branch)
        Student.objects.create(user=u, group=g, branch=branch or self.br, access_id=face)
        return User.objects.get(pk=u.pk)

    def synced(self, device, user):
        FaceSync.objects.create(device=device, user=user, employee_no=user.device_id, ok=True, digest=current_digest(user))

    def due(self):
        FaceTask.objects.update(next_at=timezone.now())

    def run_queue(self):
        return face_queue.run(budget=30, wait=0)


class QueueTests(QueueBase):
    def test_missing_people_are_sent_to_missing_terminals_only(self):
        self.synced(self.d1, self.a)
        self.assertEqual(face_queue.send([self.d1, self.d2]), (2, 3))
        self.run_queue()
        self.assertEqual(sorted(FakeTerminal.calls), [('Chiqish', '9001'), ('Chiqish', '9002'), ('Kirish', '9002')])
        self.assertEqual(FaceTask.objects.count(), 0)
        self.assertEqual(FaceSync.objects.filter(ok=True).count(), 4)
        self.assertEqual(face_queue.send([self.d1, self.d2]), (0, 0))

    def test_chosen_person_already_everywhere_is_resent(self):
        """Terminal tanimayapti / terminalda qo'lda o'chirilgan: tanlansa, hammasiga qaytadan."""
        for d in (self.d1, self.d2):
            self.synced(d, self.a)
        self.assertEqual(face_queue.send([self.d1, self.d2], [self.a.pk]), (1, 2))
        self.run_queue()
        self.assertEqual(sorted(FakeTerminal.calls), [('Chiqish', '9001'), ('Kirish', '9001')])

    def test_temporary_error_is_retried_and_keeps_old_state(self):
        self.synced(self.d1, self.a)
        FakeTerminal.errors = ['Yuz rasmini yozish: urlDownloadFail (HTTP 400)']
        face_queue.enqueue(self.d1, [self.a.pk])
        self.run_queue()
        t = FaceTask.objects.get()
        self.assertEqual((t.attempts, t.busy_until), (1, None))
        self.assertGreater(t.next_at, timezone.now())
        self.assertTrue(FaceSync.objects.get().ok)                       # eski yuz hali terminalda
        self.due()
        self.run_queue()
        self.assertFalse(FaceTask.objects.exists())

    def test_image_server_error_is_temporary(self):
        FakeTerminal.errors = ['Terminal rad etdi: checkTheImageServerConfiguration'] * 4
        face_queue.enqueue(self.d1, [self.a.pk])
        for _ in range(4):
            self.due()
            self.run_queue()
        self.assertEqual(FaceTask.objects.get().attempts, 4)            # 3 urinishda tashlab yuborilmaydi
        self.due()
        self.run_queue()
        self.assertFalse(FaceTask.objects.exists())
        self.assertTrue(FaceSync.objects.get(user=self.a).ok)

    def test_gives_up_after_a_day(self):
        FakeTerminal.errors = ['Yuz rasmini yozish: urlDownloadFail (HTTP 400)']
        face_queue.enqueue(self.d1, [self.a.pk])
        FaceTask.objects.update(created_at=timezone.now() - timedelta(hours=25))
        self.run_queue()
        self.assertFalse(FaceTask.objects.exists())
        self.assertIn('urlDownloadFail', FaceSync.objects.get(ok=False).error)

    def test_refused_photo_stops_after_three_tries(self):
        FakeTerminal.errors = ['Yuz rasmini yozish: faceNotFound (HTTP 400)'] * 3
        face_queue.enqueue(self.d1, [self.a.pk])
        for _ in range(3):
            self.due()
            self.run_queue()
        self.assertEqual(len(FakeTerminal.calls), 3)
        self.assertFalse(FaceTask.objects.exists())
        self.assertIn('faceNotFound', FaceSync.objects.get(user=self.a, ok=False).error)

    def test_offline_terminal_pauses_only_itself(self):
        FakeTerminal.errors = ["Qurilmaga ulanib bo'lmadi: terminal gateway'ga ulanmagan (offline)"]
        face_queue.enqueue(self.d1, [self.a.pk, self.b.pk])
        face_queue.enqueue(self.d2, [self.a.pk])
        self.run_queue()
        self.assertEqual([c[0] for c in FakeTerminal.calls], ['Kirish', 'Chiqish'])
        self.assertEqual(FaceTask.objects.filter(device=self.d1, next_at__gt=timezone.now()).count(), 2)

    def test_wrong_gateway_password_stops_everything(self):
        FakeTerminal.errors = ["Gateway logini yoki paroli noto'g'ri"] * 5
        face_queue.send([self.d1, self.d2])
        with self.assertLogs('access.face_queue', 'ERROR'):
            self.run_queue()
        self.assertEqual(len(FakeTerminal.calls), 1)                     # qayta-qayta urinish gateway'ni bloklaydi
        self.assertFalse(FaceTask.objects.filter(next_at__lte=timezone.now() + timedelta(minutes=25)).exists())

    def test_second_runner_steps_aside(self):
        face_queue.send([self.d1])
        FaceTask.objects.filter(user=self.a).update(busy_until=timezone.now() + timedelta(seconds=60))
        self.run_queue()
        self.assertEqual(FakeTerminal.calls, [])
        FaceTask.objects.update(busy_until=timezone.now() - timedelta(seconds=1))      # o'lib qolgan jarayon
        self.run_queue()
        self.assertEqual(len(FakeTerminal.calls), 2)

    def test_no_longer_eligible_is_dropped(self):
        face_queue.send([self.d1])
        User.objects.filter(pk=self.a.pk).update(is_active=False)
        self.run_queue()
        self.assertEqual(FakeTerminal.calls, [('Kirish', '9002')])
        self.assertFalse(FaceTask.objects.exists())

    def test_new_photo_during_sending_is_sent_again(self):
        user = self.a

        class Slow(FakeTerminal):
            def set_face(self, emp, jpeg):
                super().set_face(emp, jpeg)
                if len(FakeTerminal.calls) == 1:
                    user.photo.save('yangi.jpg', ContentFile(b'yangi'), save=True)
        face_queue.enqueue(self.d1, [user.pk])
        with mock.patch('access.face_queue.client_for', Slow):
            self.run_queue()
        self.assertEqual(len(FakeTerminal.calls), 2)
        self.assertEqual(FaceSync.objects.get().digest, current_digest(User.objects.get(pk=user.pk)))

    def test_gateway_terminals_are_not_contacted_directly(self):
        """Paneldagi ichki IP serverdan ochilmaydi: to'g'ridan-to'g'ri sync (u o'chirishi ham mumkin) bularga tegmaydi."""
        with mock.patch('access.sync.Client') as direct:
            sync.sync_in_background()
        direct.assert_not_called()
        self.assertEqual(FaceTask.objects.count(), 4)
        with override_settings(HIKGW_PASS=''):
            self.assertEqual([d.name for d in sync.direct_devices()], ['Kirish'])
            self.assertEqual(self.run_queue(), 0)
        self.assertEqual(FaceTask.objects.count(), 4)

    def test_uploaded_photo_goes_to_queue_by_itself(self):
        self.client.force_login(User.objects.create_superuser('boss', password='x'))
        for d in (self.d1, self.d2):
            self.synced(d, self.a)
        self.client.post(f'/panel/oquvchilar/{self.a.student.pk}/rasm/', {'photo': SimpleUploadedFile('a.jpg', jpeg())})
        self.assertEqual({(t.device_id, t.user_id) for t in FaceTask.objects.all()}, {(self.d1.pk, self.a.pk), (self.d2.pk, self.a.pk)})

    def test_commands(self):
        face_queue.send([self.d1])
        call_command('face_queue', stdout=StringIO())
        self.assertFalse(FaceTask.objects.exists())
        rows = [{'devIndex': 'NEW', 'name': 'x', 'ehome_id': f'spetion{self.plain.pk}', 'online': True, 'protocol': 'ehomeV5'},
                {'devIndex': 'ZZZ', 'name': 'y', 'ehome_id': 'begona', 'online': True, 'protocol': 'ehomeV5'}]
        with mock.patch('access.management.commands.gateway_link.GatewayAdmin') as admin:
            admin.return_value.devices.return_value = rows
            call_command('gateway_link', stdout=StringIO())
            self.plain.refresh_from_db()
            self.assertEqual(self.plain.gateway_id, '')
            call_command('gateway_link', commit=True, stdout=StringIO())
        self.plain.refresh_from_db()
        self.assertEqual(self.plain.gateway_id, 'NEW')


class PanelSendTests(QueueBase):
    URL = '/panel/qurilmalar/rasmlar/'

    def setUp(self):
        super().setUp()
        self.far = self.kid('far', '9003', branch=self.other)
        self.boss = User.objects.create_superuser('boss', password='x')
        self.client.force_login(self.boss)

    def test_page_shows_checkboxes_only_for_sendable(self):
        r = self.client.get(self.URL)
        self.assertContains(r, 'class="sync-one"', count=2)              # ulanmagan terminalli filial odami — yo'q
        self.assertContains(r, 'hammasini yuborish (2)')

    def test_to_send_filter(self):
        for d in (self.d1, self.d2):
            self.synced(d, self.a)
        r = self.client.get(self.URL, {'yubor': '1'})
        self.assertEqual([row['u'] for row in r.context['page']], [self.b])     # yuborilgan va terminalsiz filialdagi chiqmaydi

    def test_send_chosen(self):
        r = self.client.post(self.URL + 'yuborish/', {'ids': [self.a.pk, self.far.pk, 'x'], 'qs': 'holat=yuklanmagan'})
        self.assertRedirects(r, self.URL + '?holat=yuklanmagan')
        self.assertEqual({t.user_id for t in FaceTask.objects.all()}, {self.a.pk})
        self.assertEqual({t.created_by for t in FaceTask.objects.all()}, {self.boss})
        self.assertContains(self.client.get(self.URL), 'navbatda')
        self.assertEqual(self.client.get('/panel/qurilmalar/navbat/').json()['left'], 2)

    def test_send_all_missing_skips_synced(self):
        for d in (self.d1, self.d2):
            self.synced(d, self.a)
        self.client.post(self.URL + 'yuborish/', {'all': '1', 'back': 'devices'})
        self.assertEqual({t.user_id for t in FaceTask.objects.all()}, {self.b.pk})
        for d in (self.d1, self.d2):
            self.synced(d, self.b)
        FaceTask.objects.all().delete()
        self.client.post(self.URL + 'yuborish/', {'all': '1'})           # hammasi bor — hech kim qaytadan yuborilmaydi
        self.assertFalse(FaceTask.objects.exists())

    def test_send_all_respects_filter(self):
        self.client.post(self.URL + 'yuborish/', {'all': '1', 'qs': 'kim=ustoz'})
        self.assertFalse(FaceTask.objects.exists())

    def test_nobody_chosen(self):
        self.client.post(self.URL + 'yuborish/', {})
        self.client.post(self.URL + 'yuborish/', {'ids': [self.far.pk]})
        self.assertFalse(FaceTask.objects.exists())

    def test_cancel(self):
        face_queue.send([self.d1, self.d2])
        busy = FaceTask.objects.first()
        FaceTask.objects.filter(pk=busy.pk).update(busy_until=timezone.now() + timedelta(seconds=60))
        self.client.post('/panel/qurilmalar/navbat/bekor/')
        self.assertEqual(list(FaceTask.objects.all()), [busy])

    def test_devices_page_and_terminal_button(self):
        r = self.client.get('/panel/qurilmalar/?x=1')     # ?x — filial kartalari sahifasini chetlab o'tadi
        self.assertContains(r, 'Hammasini yuborish (2)')
        self.client.post(f'/panel/qurilmalar/{self.d1.pk}/sync/')
        self.assertEqual({t.device_id for t in FaceTask.objects.all()}, {self.d1.pk})
        self.assertEqual(FaceTask.objects.count(), 2)

    def test_permission(self):
        self.client.force_login(self.a)
        for url in ('yuborish/', '../navbat/bekor/'):
            self.assertEqual(self.client.post(self.URL + url if url == 'yuborish/' else '/panel/qurilmalar/navbat/bekor/').status_code, 403)
        self.assertFalse(FaceTask.objects.exists())

    @override_settings(HIKGW_PASS='')
    def test_without_gateway_nothing_changes(self):
        r = self.client.get(self.URL)
        self.assertNotContains(r, 'syncform')
        self.client.post(self.URL + 'yuborish/', {'all': '1'})
        self.assertFalse(FaceTask.objects.exists())
