"""Ketmagan SMS: xabar yuborgan odamga boradi (bir marta, kunduzi), o'zi ko'rib qayta yuboradi."""
from datetime import timedelta
from unittest import mock

from django.test import TestCase, override_settings
from django.utils import timezone

from billing.models import Payment
from panel.tests import make_staff
from sms import failed, tests as base
from sms.models import SmsMessage, SmsTemplate
from sms.services import send_pending

NOON = lambda: timezone.localtime().replace(hour=12, minute=0)
URL = '/panel/sms/ketmagan/'


@override_settings(ESKIZ_EMAIL='a@b.uz', ESKIZ_PASSWORD='x', SMS_BACKGROUND=False)
class FailedTests(TestCase):
    kid, fake = base.SmsTests.kid, base.SmsTests.fake

    def setUp(self):
        base.SmsTests.setUp(self)
        self.aziza = make_staff('aziza', 'Direktor', perms=['sms.send', 'students.view', 'payments.view'])
        self.aziza.branches.set([self.br])
        self.client.force_login(self.aziza)
        p = mock.patch('sms.eskiz.balance', return_value=100000)
        p.start()
        self.addCleanup(p.stop)

    def fail(self, student, phone='998901234567', by=None, tpl=None, **kw):
        return SmsMessage.objects.create(phone=phone, text='eski matn', template=tpl or self.tpl, student=student, branch=self.br, status='failed',
                                         created_by=by or self.aziza, error="Eskiz'ga ulanib bo'lmadi", batch='b1', **kw)

    def notify(self, now=None):
        with mock.patch('push.services.send') as push, mock.patch('tgbot.services.notify') as tg:
            n = failed.notify_senders(now or NOON())
        self.pushed = push.call_args_list
        self.assertEqual(len(tg.call_args_list), len(self.pushed))
        return n

    def test_only_sender_notified_once(self):
        a = self.kid('Ali', 300000)
        self.fail(a)
        self.fail(a, phone='998901111111')
        self.assertEqual(self.notify(), 1)
        self.assertEqual(self.pushed[0].args[0], [self.aziza])
        self.assertIn('2 ta SMS', self.pushed[0].args[1])
        self.assertEqual(self.pushed[0].kwargs['url'], URL)
        self.assertEqual(self.notify(), 0)

    def test_waits_for_batch_and_daytime(self):
        a = self.kid('Ali', 300000)
        self.fail(a)
        self.assertEqual(self.notify(NOON().replace(hour=23)), 0)
        q = SmsMessage.objects.create(phone='998901111111', text='x', template=self.tpl, created_by=self.aziza, batch='b1')
        self.assertEqual(self.notify(), 0)
        q.delete()
        self.assertEqual(self.notify(), 1)

    def test_resend_recalculates_and_runs_once(self):
        a, b = self.kid('Ali', 300000), self.kid('Vali', 200000, phone='901111111')
        self.fail(a)
        self.fail(b, phone='998901111111')
        Payment.objects.create(student=a, amount=100000, paid_on=timezone.localdate(), branch=self.br)
        Payment.objects.create(student=b, amount=200000, paid_on=timezone.localdate(), branch=self.br)      # to'lab bo'ldi
        self.assertContains(self.client.get('/panel/sms/'), 'Siz yuborgan 2 ta SMS ketmadi')
        r = self.client.get(URL)
        self.assertEqual((len(r.context['data']['rows']), r.context['data']['paid']), (1, 1))
        self.client.post(URL)
        self.client.post(URL)
        new = SmsMessage.objects.get(status='queued')
        self.assertEqual((new.phone, new.created_by), ('998901234567', self.aziza))
        self.assertIn('200 000', new.text)
        self.assertNotContains(self.client.get('/panel/sms/'), 'SMS ketmadi')
        with mock.patch('sms.eskiz._login', return_value='t'), mock.patch('sms.eskiz.requests.request', side_effect=self.fake):
            send_pending(budget=5)
        self.assertEqual(SmsMessage.objects.filter(status='sent').count(), 1)

    def test_others_cannot_see_or_resend(self):
        self.fail(self.kid('Ali', 300000), by=self.boss)
        self.assertEqual(self.client.get(URL).context['data']['rows'], [])
        self.client.post(URL)
        self.assertFalse(SmsMessage.objects.filter(status='queued').exists())
        self.client.force_login(make_staff('rahbar', 'Filial rahbari'))
        self.assertEqual(self.client.get(URL).status_code, 403)

    def test_normal_send_clears_old_failures(self):
        a = self.kid('Ali', 300000)
        self.fail(a)
        self.client.post('/panel/sms/qarzdorlar/', {'matn': self.tpl.pk, 'confirm': 'ha'})
        self.assertEqual(SmsMessage.objects.filter(status='queued').count(), 1)
        self.assertEqual(failed.count_for(self.aziza), 0)

    def test_rejected_by_provider_is_shown_not_resent(self):
        self.fail(self.kid('Ali', 300000), provider_id='p1', provider_status='REJECTED')
        self.assertContains(self.client.get(URL), 'Eskiz yetkaza olmagan')
        self.client.post(URL)
        self.assertFalse(SmsMessage.objects.filter(status='queued').exists())
        self.client.post(URL, {'amal': 'yopish'})
        self.assertEqual(failed.count_for(self.aziza), 0)

    def test_old_and_inactive_template(self):
        a = self.kid('Ali', 300000)
        self.fail(a, created_at=timezone.now() - timedelta(days=5))
        self.assertEqual(failed.count_for(self.aziza), 0)
        off = SmsTemplate.objects.create(name='Eski', text='Salom', kind='other', is_active=False)
        self.fail(a, tpl=off)
        self.assertEqual(self.client.get(URL).context['data']['off'], 1)

