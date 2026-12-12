"""Brauzer bildirishnomalari: obuna, yuborish, e'lon va bosqich eslatmalari."""
import json
from datetime import date
from unittest.mock import MagicMock, patch

from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse

from academics import stages
from academics.models import Course, Group, Level, Subject, Teaching
from academics.test_levels import staff
from accounts.models import User
from notices.models import Announcement
from org.models import Branch, Organization

from . import reminders, services
from .models import StageReminder, Subscription

KEYS = override_settings(VAPID_PUBLIC_KEY='pub', VAPID_PRIVATE_KEY='priv',
                         PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])


def sub(user, n=1):
    return Subscription.objects.create(user=user, endpoint=f'https://push.example/{user.pk}/{n}', p256dh='k', auth='a')


@KEYS
class SubscribeTests(TestCase):
    def setUp(self):
        self.u = User.objects.create_user(username='ustoz', password='x', role='teacher')
        self.client.force_login(self.u)

    def post(self, name, data):
        return self.client.post(reverse(name), json.dumps(data), content_type='application/json')

    @patch('push.services.send')
    def test_subscribe_saves_and_moves_device_to_new_owner(self, send):
        data = {'endpoint': 'https://fcm.googleapis.com/x', 'keys': {'p256dh': 'P', 'auth': 'A'}, 'hello': True}
        self.assertEqual(self.post('push:subscribe', data).status_code, 200)
        self.assertEqual(Subscription.objects.get().user, self.u)
        send.assert_called_once()                                  # sinov xabari
        other = User.objects.create_user(username='boshqa', password='x', role='teacher')
        self.client.force_login(other)
        self.post('push:subscribe', {**data, 'hello': False})
        self.assertEqual(Subscription.objects.get().user, other)   # bitta qurilma — bitta egasi

    def test_bad_data_rejected_and_unsubscribe(self):
        self.assertEqual(self.post('push:subscribe', {'endpoint': 'http://x', 'keys': {}}).status_code, 400)
        s = sub(self.u)
        self.post('push:unsubscribe', {'endpoint': s.endpoint})
        self.assertFalse(Subscription.objects.exists())

    def test_login_required(self):
        self.client.logout()
        self.assertEqual(self.post('push:subscribe', {}).status_code, 302)

    def test_card_on_teacher_page_and_sw_handles_push(self):
        self.assertContains(self.client.get(reverse('journal:teacher_home')), 'id="pushCard"')
        self.assertContains(self.client.get('/sw.js'), "addEventListener('push'")
        with override_settings(VAPID_PRIVATE_KEY=''):
            self.assertNotContains(self.client.get(reverse('journal:teacher_home')), 'id="pushCard"')


@KEYS
class SendTests(TestCase):
    def setUp(self):
        self.u = User.objects.create_user(username='ustoz', password='x', role='teacher')

    @patch('pywebpush.webpush')
    def test_send_and_drop_expired(self, wp):
        from pywebpush import WebPushException
        a, b = sub(self.u, 1), sub(self.u, 2)

        def fake(info, payload, **kw):
            if info['endpoint'] == b.endpoint:
                raise WebPushException('gone', response=MagicMock(status_code=410))
        wp.side_effect = fake
        self.assertEqual(services.send([self.u], 'Salom', 'matn', '/elonlar/'), 1)
        self.assertEqual(json.loads(wp.call_args_list[0][0][1])['title'], 'Salom')
        self.assertEqual(list(Subscription.objects.values_list('pk', flat=True)), [a.pk])   # 410 — o'chirildi
        a.refresh_from_db()
        self.assertIsNotNone(a.last_sent_at)

    @patch('pywebpush.webpush')
    def test_no_keys_no_send(self, wp):
        sub(self.u)
        with override_settings(VAPID_PRIVATE_KEY=''):
            self.assertEqual(services.send([self.u], 'x'), 0)
        wp.assert_not_called()

    @patch('push.services.send')
    def test_announcement_sends_to_recipients(self, send):
        Announcement.objects.create(title='Yig‘ilish', body='Ertaga 9:00', audience='teachers')
        send.assert_called_once()
        users, title = send.call_args[0][:2]
        self.assertIn(self.u, users)
        self.assertIn('Yig‘ilish', title)
        Announcement.objects.create(title='[Sinov] x', body='y', audience='teachers')
        self.assertEqual(send.call_count, 1)


@KEYS
class StageReminderTests(TestCase):
    def setUp(self):
        cache.clear()
        org = Organization.objects.create(name='Markaz', kind='center')
        self.br = Branch.objects.create(organization=org, name='Filial 1')
        other = Branch.objects.create(organization=org, name='Filial 2')
        lvl = Level.objects.create(course=Course.objects.create(organization=org, name='Ingliz', order=1),
                                   name='Intermediate', order=4, monthly_price=295_000)
        self.g = Group.objects.create(name='Inter 4-6', branch=self.br, level=lvl, stage_started_on=date(2026, 9, 25))
        self.end = stages.ends_on(self.g)                          # 24.12.2026
        self.teacher = User.objects.create_user(username='ustoz', password='x', role='teacher')
        Teaching.objects.create(group=self.g, teacher=self.teacher, subject=Subject.objects.create(name='Ingliz tili'))
        self.boss = staff('boss', 'Filial rahbari', [self.br])
        self.far = staff('far', 'Filial rahbari', [other])         # boshqa filial — olmaydi
        self.owner = User.objects.create_superuser(username='egasi', password='x')

    def day(self, n):
        from datetime import timedelta
        return self.end - timedelta(days=n)

    @patch('tgbot.services.notify')
    @patch('push.services.send')
    def test_days_and_recipients(self, send, notify):
        self.assertEqual(reminders.send_due(self.day(7)), (0, 0))  # 7 kun — eslatma kuni emas
        self.assertEqual(reminders.send_due(self.day(10)), (1, 2))
        got = {c[0][0][0].username: c for c in send.call_args_list}
        self.assertEqual(set(got), {'ustoz', 'boss'})
        self.assertIn('10 kun qoldi', got['ustoz'][0][1])
        self.assertEqual(got['ustoz'][0][3], f'/ustoz/bosqich/{self.g.pk}/')
        self.assertEqual(got['boss'][0][3], '/panel/sinflar/bosqichlar/')
        notify.assert_called_once()                                 # Telegram — faqat rahbarga
        self.assertEqual(notify.call_args[0][0], [self.boss])
        self.assertEqual(reminders.send_due(self.day(10)), (0, 0))  # qayta ishlasa takrorlamaydi
        reminders.send_due(self.day(0))
        self.assertIn('bugun tugaydi', send.call_args[0][1])
        self.assertEqual(StageReminder.objects.count(), 2)

    @patch('tgbot.services.notify')
    @patch('push.services.send')
    def test_several_groups_in_one_message(self, send, notify):
        g2 = Group.objects.create(name='Inter 2', branch=self.br, level=self.g.level, stage_started_on=self.g.stage_started_on)
        self.assertEqual(reminders.send_due(self.day(3)), (2, 2))
        boss_call = next(c for c in send.call_args_list if c[0][0][0] == self.boss)
        self.assertIn('2 ta guruhda', boss_call[0][1])
        self.assertIn(g2.name, boss_call[0][2])

    @patch('push.services.send')
    def test_dry_run_sends_nothing(self, send):
        self.assertEqual(reminders.send_due(self.day(14), dry=True), (1, 2))
        send.assert_not_called()
        self.assertFalse(StageReminder.objects.exists())
