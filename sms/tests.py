from datetime import date
from unittest import mock

from django.core.cache import cache
from django.test import TestCase, override_settings

from academics.models import Group
from accounts.models import Student, User
from billing.models import Charge
from org.models import Branch, Organization
from sms import eskiz
from sms.models import SmsMessage, SmsTemplate
from sms.services import normalize_phone, parts, send_pending


class Resp:
    def __init__(self, code, body):
        self.status_code, self._body = code, body

    def json(self):
        return self._body


@override_settings(ESKIZ_EMAIL='a@b.uz', ESKIZ_PASSWORD='x', SMS_BACKGROUND=False,
                   CACHES={'default': {'BACKEND': 'django.core.cache.backends.locmem.LocMemCache'}})
class SmsTests(TestCase):
    def setUp(self):
        cache.clear()
        self.org = Organization.objects.create(name='Maktab', kind='school')
        self.br = Branch.objects.create(organization=self.org, name='Asosiy')
        self.g = Group.objects.create(name='5-A', branch=self.br)
        self.boss = User.objects.create_superuser('boss', password='x')
        self.client.force_login(self.boss)
        self.tpl = SmsTemplate.objects.create(name='Qarz', text='Hurmatli ota-ona! {ism} ning qarzi {summa} so\'m.', kind='debt')
        self.calls = []

    def kid(self, name, debt, phone='901234567'):
        u = User.objects.create_user(f'st_{name}', first_name=name, last_name='Test', role='student')
        s = Student.objects.create(user=u, group=self.g, branch=self.br)
        if phone:
            p = User.objects.create_user(f'p_{name}', role='parent', phone=phone)
            s.parents.add(p)
        if debt:
            Charge.objects.create(student=s, month=date.today().replace(day=1), amount=debt, base_price=debt)
        return s

    def fake(self, method, url, **kw):
        self.calls.append((method, url, kw.get('data')))
        if url.endswith('/message/sms/send'):
            return Resp(200, {'id': 'abc-1', 'status': 'waiting'})
        return Resp(200, {'data': {'status': 'DELIVERED'}})

    def test_phone_and_parts(self):
        self.assertEqual(normalize_phone('+998 (90) 123-45-67'), '998901234567')
        self.assertEqual(normalize_phone('90 123 45 67'), '998901234567')
        self.assertEqual(normalize_phone('12345'), '')
        self.assertEqual(parts('a' * 160), 1)
        self.assertEqual(parts('a' * 259), 2)

    def test_preview_then_send_to_debtors(self):
        self.kid('Ali', 300000)
        self.kid('Vali', 0)
        self.kid('Soli', 100000, phone='')
        r = self.client.post('/panel/sms/qarzdorlar/', {'matn': self.tpl.pk})
        self.assertContains(r, 'Test Ali ning qarzi 300 000 so')
        self.assertEqual(r.context['data']['students'], 2)
        self.assertEqual(len(r.context['data']['no_phone']), 1)
        self.assertFalse(SmsMessage.objects.exists())                      # ko'rib chiqishda hech narsa yuborilmaydi
        with mock.patch('sms.eskiz._login', return_value='tok'), mock.patch('sms.eskiz.requests.request', side_effect=self.fake):
            self.client.post('/panel/sms/qarzdorlar/', {'matn': self.tpl.pk, 'confirm': 'ha'})
            send_pending(budget=5)
        m = SmsMessage.objects.get()
        self.assertEqual((m.phone, m.status, m.provider_id), ('998901234567', 'sent', 'abc-1'))
        self.assertEqual(self.calls[0][2]['mobile_phone'], '998901234567')
        # 20 soat ichida qayta bosilsa — takror ketmaydi
        r = self.client.post('/panel/sms/qarzdorlar/', {'matn': self.tpl.pk})
        self.assertEqual((len(r.context['data']['rows']), r.context['data']['repeat']), (0, 1))

    def test_token_refreshed_on_401(self):
        answers = [Resp(401, {}), Resp(200, {'id': 'x2'})]
        with mock.patch('sms.eskiz._login', side_effect=['t1', 't2']) as login, \
                mock.patch('sms.eskiz.requests.request', side_effect=lambda *a, **k: answers.pop(0)):
            self.assertEqual(eskiz.send('998901234567', 'Salom'), 'x2')
        self.assertEqual(login.call_count, 2)

    def test_rejected_text_marked_failed(self):
        SmsMessage.objects.create(phone='998901234567', text='x', template=self.tpl)
        with mock.patch('sms.eskiz._login', return_value='t'), \
                mock.patch('sms.eskiz.requests.request', return_value=Resp(400, {'message': 'Matn tasdiqlanmagan'})):
            send_pending(budget=5)
        m = SmsMessage.objects.get()
        self.assertEqual(m.status, 'failed')
        self.assertIn('tasdiqlanmagan', m.error)

    @override_settings(ESKIZ_EMAIL='')
    def test_not_configured_keeps_queue(self):
        SmsMessage.objects.create(phone='998901234567', text='x', template=self.tpl)
        self.assertEqual(send_pending(budget=5), (0, 0))
        self.assertEqual(SmsMessage.objects.get().status, 'queued')
        self.assertContains(self.client.get('/panel/sms/'), 'Eskiz ulanmagan')

    def test_unknown_placeholder_rejected_and_permission(self):
        r = self.client.post('/panel/sms/matn/', {'name': 'X', 'kind': 'debt', 'text': 'Salom {familiya}', 'is_active': 'on'})
        self.assertContains(r, "Noma&#x27;lum o&#x27;zgaruvchi")
        from panel.tests import make_staff
        self.client.force_login(make_staff('rahbar', 'Filial rahbari'))
        self.assertEqual(self.client.get('/panel/sms/').status_code, 403)

    def test_delivered_status(self):
        from datetime import timedelta
        from django.utils import timezone
        from sms.services import check_delivery
        SmsMessage.objects.create(phone='998901234567', text='x', template=self.tpl, status='sent', provider_id='p1',
                                  sent_at=timezone.now() - timedelta(minutes=5))
        with mock.patch('sms.eskiz._login', return_value='t'), mock.patch('sms.eskiz.requests.request', side_effect=self.fake):
            check_delivery()
        self.assertEqual(SmsMessage.objects.get().status, 'delivered')

    def test_link_visible_for_founder_and_on_debtors_page(self):
        self.assertContains(self.client.get('/panel/'), 'SMS yuborish')               # rahbariyat (qisqa menyu)
        self.assertContains(self.client.get('/panel/tolovlar/qarzdorlar/'), 'Qarzdorlarga SMS')

    def test_test_sms_visible_in_own_log(self):
        """Sinov SMS filialga bog'lanmaydi — filial bilan cheklangan xodim (yoki ish maydoni tanlangan founder) jurnalida ham
        o'zi yuborgani ko'rinadi, boshqa xodimnikisi esa yo'q."""
        from panel.tests import make_staff
        me = make_staff('direktor', 'Direktor', perms=['sms.send'])
        me.branches.set([self.br])
        other = make_staff('boshqa', 'Direktor', perms=['sms.send'])
        other.branches.set([self.br])
        self.client.force_login(me)
        self.client.post('/panel/sms/sinov/', {'matn': self.tpl.pk, 'telefon': '90 123 45 67', 'ism': 'Ali', 'summa': '100 000'})
        mine = SmsMessage.objects.get()
        self.assertIsNone(mine.branch_id)
        self.assertIn(mine, self.client.get('/panel/sms/').context['log'])
        self.client.force_login(other)
        self.assertNotIn(mine, self.client.get('/panel/sms/').context['log'])
