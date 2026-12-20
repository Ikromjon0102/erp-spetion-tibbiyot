"""Filial xonalari (2026-12-06): ro'yxat, nom o'zgarishi guruh/darslarga o'tadi, band xona, alohida kun xonasi saqlanadi."""
import datetime

from django.test import TestCase, override_settings
from django.urls import reverse

from academics import center_schedule as cs
from academics.models import Group, Lesson, Room, Subject, Teaching
from academics.rooms import label, normalize
from accounts.models import User
from org.models import Branch, Organization


@override_settings(PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])
class RoomTests(TestCase):
    def setUp(self):
        org = Organization.objects.create(name='Sinov markaz', kind='center')
        self.b = Branch.objects.create(organization=org, name='Filial')
        self.t = User.objects.create_user('t', role='teacher', first_name='Ali', last_name='Valiyev')
        self.g = Group.objects.create(name='Beginner 1-3 T', branch=self.b, weekdays='024', start_time=datetime.time(13),
                                      lesson_minutes=120, room='8')
        Teaching.objects.create(group=self.g, subject=Subject.objects.create(name='Ingliz tili'), teacher=self.t)
        cs.sync_lessons(self.g)
        Room.objects.create(branch=self.b, name='8')
        boss = User.objects.create_user('boss', password='x', role='staff', is_superuser=True, is_staff=True)
        self.client.force_login(boss)

    def test_labels(self):
        self.assertEqual([normalize(x) for x in ('8-xona', ' 8 xona', 'Oxford ')], ['8', '8', 'Oxford'])
        self.assertEqual((label('8'), label('Oxford'), label('')), ('8-xona', 'Oxford', ''))
        self.assertIn('8-xona', cs.schedule_label(self.g))

    def test_add_and_rename_updates_lessons(self):
        url = reverse('panel:rooms')
        self.client.post(url, {'action': 'add', 'branch': self.b.pk, 'name': '9-xona'})
        self.assertTrue(Room.objects.filter(branch=self.b, name='9').exists())
        r8 = Room.objects.get(branch=self.b, name='8')
        self.client.post(url, {'action': 'rename', 'room': r8.pk, 'name': 'Oxford'})
        self.g.refresh_from_db()
        self.assertEqual(self.g.room, 'Oxford')
        self.assertEqual(set(Lesson.objects.filter(active=True).values_list('room', flat=True)), {'Oxford'})
        self.assertIn('Oxford', self.client.get(url).content.decode())

    def test_rooms_in_menu(self):
        # Xonalar Sozlamalar menyusida ko'rinadi (avval faqat «Dars jadvali» tepasidagi tugmada edi — topilmas edi)
        html = self.client.get(reverse('panel:schedule')).content.decode()
        self.assertGreaterEqual(html.count(reverse('panel:rooms')), 2)
        self.assertEqual(self.client.get(reverse('panel:rooms')).context['nav'], 'rooms')

    def test_delete_used_room_only_hides(self):
        r8 = Room.objects.get(branch=self.b, name='8')
        self.client.post(reverse('panel:rooms'), {'action': 'delete', 'room': r8.pk})
        r8.refresh_from_db()
        self.assertFalse(r8.is_active)

    def test_per_day_room_kept_when_group_room_changes(self):
        mon = Lesson.objects.get(active=True, weekday=0)
        Room.objects.create(branch=self.b, name='Oxford')
        Room.objects.create(branch=self.b, name='5')
        mon.room = 'Oxford'
        mon.save()
        self.g.room = '5'
        self.g.save()
        cs.sync_lessons(self.g, old_room='8')
        rooms = dict(Lesson.objects.filter(active=True).values_list('weekday', 'room'))
        self.assertEqual(rooms, {0: 'Oxford', 2: '5', 4: '5'})

    def test_lesson_form_room_busy(self):
        other = Group.objects.create(name='Elementary 1-3 T', branch=self.b)
        r = self.client.post(reverse('panel:lesson_add'), {'group': other.pk, 'new_subject': 'Ingliz tili', 'weekday': 0, 'period': 1,
                                                           'start': '14:00', 'end': '15:00', 'room': '8'})
        self.assertContains(r, 'shu vaqtda band')
        self.assertFalse(Lesson.objects.filter(teaching__group=other).exists())

    def test_group_form_offers_branch_rooms(self):
        Room.objects.create(branch=self.b, name='Oxford')
        body = self.client.get(reverse('panel:group_edit', args=[self.g.pk])).content.decode()
        self.assertIn('<option value="Oxford"', body)
        self.assertIn('<option value="8" selected', body)
        body = self.client.get(reverse('panel:lesson_add')).content.decode()
        self.assertIn('<option value="Oxford"', body)
