"""Yuz rasmi / terminal holati: rasmsiz, Face ID siz, yuklanmagan, xato, terminalsiz filial; «Yuz rasmlari» sahifasi va ro'yxat filtrlari."""
import shutil
import sys
import tempfile
from io import StringIO

from django.core.cache import cache
from django.core.files.base import ContentFile
from django.core.management import call_command
from django.test import TestCase, override_settings

from academics.models import Group
from access.face_status import current_digest, statuses
from access.models import Device, FaceSync
from accounts.models import Student, User
from org.models import Branch, Organization

MEDIA = tempfile.mkdtemp()


@override_settings(MEDIA_ROOT=MEDIA)
class FaceStatusTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA, ignore_errors=True)

    def setUp(self):
        cache.clear()
        org = Organization.objects.create(name='Rasm maktabi', kind='school')
        self.br = Branch.objects.create(organization=org, name='Asosiy')
        self.no_dev_branch = Branch.objects.create(organization=org, name='Terminalsiz')
        self.dev = Device.objects.create(name='Kirish-1', direction='in', branch=self.br)
        self.group = Group.objects.create(name='5-A', branch=self.br)
        self.no_photo = self.student('np', None, '9001')
        self.no_faceid = self.student('nf', b'img-nf', '')
        self.pending = self.student('pe', b'img-pe', '9003')
        self.ok = self.student('ok', b'img-ok', '9004')
        self.err = self.student('er', b'img-er', '9005')
        self.far = self.student('fa', b'img-fa', '9006', branch=self.no_dev_branch)
        self.far_np = self.student('fn', None, '9007', branch=self.no_dev_branch)       # terminalsiz filialda rasm kerak emas
        FaceSync.objects.create(device=self.dev, user=self.ok.user, employee_no='9004', ok=True, digest=current_digest(self.ok.user))
        FaceSync.objects.create(device=self.dev, user=self.err.user, employee_no='9005', ok=False, error='Yuz topilmadi')
        self.teacher = User.objects.create_user('tch', first_name='Rasmsiz', last_name='Ustoz', role=User.Role.TEACHER)
        self.teacher.branches.set([self.br])

    def student(self, name, photo, face, branch=None):
        u = User.objects.create_user(f'st_{name}', first_name=name.upper(), last_name='Test', role=User.Role.STUDENT)
        if photo:
            u.photo.save(f'{name}.jpg', ContentFile(photo), save=True)
        group = self.group if branch is None else Group.objects.create(name=f'g-{name}', branch=branch)
        st = Student.objects.create(user=u, group=group, branch=branch or self.br, access_id=face or None)
        if not face:                                   # yangi o'quvchiga Face ID o'zi beriladi — sinov uchun olib tashlaymiz
            Student.objects.filter(pk=st.pk).update(access_id=None)
            st.refresh_from_db()
        return st

    def test_each_status(self):
        st = statuses(User.objects.filter(role=User.Role.STUDENT).select_related('student').prefetch_related('branches'))
        got = {u: st[s.user_id]['code'] for u, s in [('np', self.no_photo), ('nf', self.no_faceid), ('pe', self.pending),
                                                       ('ok', self.ok), ('er', self.err), ('fa', self.far), ('fn', self.far_np)]}
        self.assertEqual(got, {'np': 'no_photo', 'nf': 'no_faceid', 'pe': 'pending', 'ok': 'ok', 'er': 'error', 'fa': 'no_device',
                               'fn': 'no_device'})
        self.assertIn('Yuz topilmadi', st[self.err.user_id]['detail'])

    def test_new_photo_makes_synced_person_pending_again(self):
        self.ok.user.photo.save('ok2.jpg', ContentFile(b'new-image'), save=True)
        self.assertEqual(statuses([User.objects.get(pk=self.ok.user_id)])[self.ok.user_id]['code'], 'pending')

    def test_unconnected_terminals_are_unknown_not_pending(self):
        """Yuklash yozuvi umuman yo'q terminallar (rasmlar joyida qo'lda yuklangan) — «noma'lum»; face_mark dan keyin aniq."""
        org = Organization.objects.create(name='Ulanmagan', kind='school')
        br = Branch.objects.create(organization=org, name='Asosiy')
        Device.objects.create(name='Eski-1', direction='in', branch=br)
        s = self.student('un', b'img-un', '9010', branch=br)
        np = self.student('un2', None, '9011', branch=br)
        st = statuses([User.objects.get(pk=s.user_id), User.objects.get(pk=np.user_id)])
        self.assertEqual(st[s.user_id]['code'], 'untracked')
        self.assertIn('Eski-1', st[s.user_id]['detail'])
        self.assertEqual(st[np.user_id]['code'], 'no_photo')        # rasmsizlik baribir ko'rinadi
        dev = Device.objects.get(name='Eski-1')
        old, sys.stdin = sys.stdin, StringIO('["9010", "7777"]')
        try:
            out = StringIO()
            call_command('face_mark', device=[dev.pk], stdout=out)
        finally:
            sys.stdin = old
        self.assertIn('yozildi 1', out.getvalue())
        self.assertIn('notanish 1', out.getvalue())
        self.assertEqual(statuses([User.objects.get(pk=s.user_id)])[s.user_id]['code'], 'ok')

    def test_face_mark_like(self):
        dev2 = Device.objects.create(name='Chiqish-1', direction='out', branch=self.br)
        call_command('face_mark', device=[dev2.pk], like=self.dev.pk, stdout=StringIO())
        st = statuses([User.objects.get(pk=self.ok.user_id), User.objects.get(pk=self.pending.user_id)])
        self.assertEqual(st[self.ok.user_id]['code'], 'ok')              # ikkala terminalda bor
        self.assertEqual(st[self.pending.user_id]['code'], 'pending')

    def test_page_counts_filter_and_excel(self):
        self.client.force_login(User.objects.create_superuser('boss', password='x'))
        r = self.client.get('/panel/qurilmalar/rasmlar/')
        self.assertEqual(r.status_code, 200)
        chips = {c['slug']: c['n'] for c in r.context['chips']}
        self.assertEqual((chips['yoq'], chips['faceid'], chips['yuklanmagan'], chips['xato'], chips['tayyor']), (2, 1, 1, 1, 1))
        r = self.client.get('/panel/qurilmalar/rasmlar/', {'holat': 'xato'})
        self.assertEqual([row['u'] for row in r.context['page']], [self.err.user])
        r = self.client.get('/panel/qurilmalar/rasmlar/', {'kim': 'ustoz', 'holat': 'yoq'})
        self.assertEqual([row['u'] for row in r.context['page']], [self.teacher])
        r = self.client.get('/panel/qurilmalar/rasmlar/', {'holat': 'yoq', 'export': 'xlsx'})
        self.assertEqual(r['Content-Type'], 'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet')

    def test_list_filters(self):
        self.client.force_login(User.objects.create_superuser('boss', password='x'))
        r = self.client.get('/panel/oquvchilar/', {'rasm': 'yuklanmagan'})
        self.assertEqual([row['s'] for row in r.context['rows']], [self.pending])
        r = self.client.get('/panel/oquvchilar/', {'rasm': 'yoq'})
        self.assertEqual([row['s'] for row in r.context['rows']], [self.no_photo])
        r = self.client.get('/panel/ustozlar/', {'rasm': 'yoq'})
        self.assertEqual([row['u'] for row in r.context['rows']], [self.teacher])

    def test_needs_devices_permission(self):
        self.client.force_login(self.teacher)
        self.assertEqual(self.client.get('/panel/qurilmalar/rasmlar/').status_code, 403)
