"""VIP (founder va oilasi): yuzi hamma tashkilotlarning hamma terminalida (2026-12-18)."""
from django.core.files.uploadedfile import SimpleUploadedFile

from access import face_queue
from access.face_status import statuses
from access.models import Device, FaceRemoval, FaceSync, FaceTask
from access.sync import eligible_users
from access.test_face_queue import FakeTerminal, QueueBase, jpeg
from accounts.models import User
from org.models import Branch, Organization
from panel.tests import make_staff

URL = '/panel/qurilmalar/vip/'


class VipTests(QueueBase):
    def setUp(self):
        super().setUp()
        org2 = Organization.objects.create(name='Bog\'cha', kind='kindergarten')
        self.kg = Branch.objects.create(organization=org2, name='Bog\'cha')
        self.d3 = Device.objects.create(name='Bogcha kirish', direction='in', branch=self.kg, gateway_id='dev-3')
        self.boss = User.objects.create_superuser('boss', password='x')
        self.client.force_login(self.boss)

    def add(self, name='Founder', photo=True):
        data = {'first_name': name, 'last_name': 'Aka'}
        if photo:
            data['photo'] = SimpleUploadedFile('f.jpg', jpeg(), 'image/jpeg')
        r = self.client.post(URL, data)
        self.assertEqual(r.status_code, 302)
        return User.objects.get(role=User.Role.VIP, first_name=name)

    def test_added_vip_goes_to_every_terminal_of_every_org(self):
        vip = self.add()
        self.assertTrue(vip.access_id.startswith('60'))
        self.assertFalse(vip.has_usable_password())
        self.assertEqual({t.device_id for t in FaceTask.objects.filter(user=vip)}, {self.d1.pk, self.d2.pk, self.d3.pk})
        self.run_queue()
        self.assertEqual(FaceSync.objects.filter(user=vip, ok=True).count(), 3)
        self.assertIn(vip, eligible_users(self.d3))
        self.assertEqual(statuses([vip])[vip.pk]['code'], 'ok')
        self.assertContains(self.client.get(URL), '3 / 3')

    def test_vip_without_photo_is_not_sent(self):
        vip = self.add(photo=False)
        self.assertFalse(FaceTask.objects.filter(user=vip).exists())
        r = self.client.post(f'{URL}{vip.pk}/rasm/', {'photo': SimpleUploadedFile('f.jpg', jpeg(), 'image/jpeg')})
        self.assertEqual(r.status_code, 302)
        self.assertEqual(FaceTask.objects.filter(user=vip).count(), 3)

    def test_turn_off_removes_from_all_terminals_and_back(self):
        vip = self.add()
        self.run_queue()
        self.client.post(f'{URL}{vip.pk}/holat/')
        vip.refresh_from_db()
        self.assertFalse(vip.is_active)
        self.assertEqual({r.device_id for r in FaceRemoval.objects.filter(employee_no=vip.access_id)}, {self.d1.pk, self.d2.pk, self.d3.pk})
        self.assertNotIn(vip, eligible_users(self.d1))
        FaceRemoval.objects.all().delete()
        FaceSync.objects.all().delete()
        self.client.post(f'{URL}{vip.pk}/holat/')
        self.assertEqual(FaceTask.objects.filter(user=vip).count(), 3)

    def test_vip_not_in_staff_lists(self):
        vip = self.add()
        self.run_queue()                                                 # navbat kartasida ism ko'rinishi mumkin
        self.client.get(URL)                                             # «qo'shildi» xabari shu yerda ko'rsatiladi
        self.assertNotIn(vip, User.objects.filter(role__in=[User.Role.TEACHER, User.Role.STAFF]))
        r = self.client.get('/panel/qurilmalar/rasmlar/')
        self.assertNotContains(r, 'Founder Aka')

    def test_only_whole_org_leaders(self):
        leader = make_staff('rahbar', 'Direktor')
        leader.branches.add(self.br)
        self.client.force_login(leader)
        self.assertEqual(self.client.get(URL).status_code, 403)
        self.assertEqual(self.client.post(URL, {'first_name': 'X'}).status_code, 403)
        self.assertFalse(User.objects.filter(role=User.Role.VIP).exists())
        self.assertNotContains(self.client.get('/panel/qurilmalar/'), URL)
