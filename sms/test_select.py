"""Tanlab SMS yuborish va Eskiz'dan matn qo'shish (2026-12-22). Ma'lumot — to'qima."""
from unittest import mock

from django.core.cache import cache
from django.test import TestCase, override_settings

from academics.models import Group
from accounts.models import Student, User
from org.models import Branch, Organization
from panel.models import AuditLog
from panel.tests import make_staff
from sms.models import SmsMessage, SmsTemplate

ESKIZ = [
    {'id': 501, 'text': "Assalomu aleykum! Farzandingiz to'lovlarini kechiktirmasdan topshirishingizni so'raymiz.", 'status': 'service', 'vars': False},
    {'id': 502, 'text': "Tug'ilgan kuningiz bilan tabriklaymiz!", 'status': 'reklama', 'vars': False},
    {'id': 503, 'text': 'Farzandingiz %w{1,15} darsga kelmadi', 'status': 'service', 'vars': True},
    {'id': 504, 'text': 'Moderatsiyadagi matn', 'status': 'moderation', 'vars': False},
]


@override_settings(ESKIZ_EMAIL='a@b.uz', ESKIZ_PASSWORD='x', SMS_BACKGROUND=False,
                   CACHES={'default': {'BACKEND': 'django.core.cache.backends.locmem.LocMemCache'}})
class SelectTests(TestCase):
    def setUp(self):
        cache.clear()
        self.school = Organization.objects.create(name='Maktab', kind='school')
        self.center = Organization.objects.create(name='Markaz', kind='center')
        self.br = Branch.objects.create(organization=self.school, name='Asosiy')
        self.cbr = Branch.objects.create(organization=self.center, name='Filial')
        self.g = Group.objects.create(name='5-A', branch=self.br)
        self.g2 = Group.objects.create(name='6-B', branch=self.br)
        self.boss = User.objects.create_superuser('boss', password='x')
        self.client.force_login(self.boss)
        self.tpl = SmsTemplate.objects.create(name='Umumiy', text="Hurmatli ota-ona! {ism} — maktabda yig'ilish.", kind='other')
        self.school_tpl = SmsTemplate.objects.create(name='Maktab', text='Maktab matni', kind='other', organization=self.school)
        self.ali = self.kid('Ali', self.g, '901111111')
        self.vali = self.kid('Vali', self.g, '902222222')
        self.gani = self.kid('Gani', self.g2, '903333333')
        self.nophone = self.kid('Telsiz', self.g, None)
        self.far = self.kid('Uzoq', None, '904444444', branch=self.cbr)

    def kid(self, name, group, phone, branch=None):
        u = User.objects.create_user(f'st_{name}', first_name=name, last_name='Test', role='student')
        s = Student.objects.create(user=u, group=group, branch=branch or self.br)
        if phone:
            p = User.objects.create_user(f'p_{name}', role='parent', phone=phone)
            s.parents.add(p)
        return s

    def post(self, **data):
        return self.client.post('/panel/sms/tanlab/', data)

    def test_preview_then_send_selected(self):
        r = self.post(ids=[self.ali.pk, self.vali.pk, self.nophone.pk], matn=self.tpl.pk)
        self.assertEqual(r.status_code, 200)
        d = r.context['data']
        self.assertEqual((len(d['rows']), len(d['no_phone'])), (2, 1))
        self.assertIn('Test Ali', d['rows'][0][1])
        self.assertFalse(SmsMessage.objects.exists())                      # ko'rib chiqishda yuborilmaydi
        self.post(ids=[self.ali.pk, self.vali.pk, self.nophone.pk], matn=self.tpl.pk, confirm='ha')
        self.assertEqual(sorted(SmsMessage.objects.values_list('phone', flat=True)), ['998901111111', '998902222222'])
        self.assertEqual(set(SmsMessage.objects.values_list('branch_id', flat=True)), {self.br.pk})
        self.assertTrue(AuditLog.objects.filter(verb='Tanlab SMS yubordi').exists())

    def test_all_from_filter(self):
        r = self.post(all='1', qs=f'sinf={self.g.pk}', matn=self.tpl.pk)
        self.assertEqual({s.pk for s in r.context['students']}, {self.ali.pk, self.vali.pk, self.nophone.pk})   # Gani — boshqa sinf

    def test_org_template_excludes_other_org_and_options(self):
        r = self.post(ids=[self.ali.pk, self.far.pk], matn=self.school_tpl.pk)
        d = r.context['data']
        self.assertEqual([s.pk for s in d['other_org']], [self.far.pk])
        self.assertEqual([row[2].pk for row in d['rows']], [self.ali.pk])
        r = self.post(ids=[self.far.pk])                                    # faqat markaz — maktab matni tanlovda yo'q
        self.assertNotIn(self.school_tpl, r.context['options'])

    def test_scope_and_permission(self):
        head = make_staff('rahbar', 'Filial rahbari', perms=['sms.send', 'students.view'])
        head.branches.set([self.cbr])
        self.client.force_login(head)
        r = self.post(ids=[self.ali.pk, self.far.pk], matn=self.tpl.pk)
        self.assertEqual([s.pk for s in r.context['students']], [self.far.pk])   # boshqa filial o'quvchisi tushib qoladi
        self.assertContains(self.client.get('/panel/oquvchilar/'), 'Tanlanganlarga SMS')
        plain = make_staff('admin2', 'Reception', perms=['students.view'])
        plain.branches.set([self.br])
        self.client.force_login(plain)
        self.assertNotContains(self.client.get('/panel/oquvchilar/'), 'Tanlanganlarga SMS')
        self.assertEqual(self.post(ids=[self.ali.pk], matn=self.tpl.pk).status_code, 403)

    def test_import_from_eskiz(self):
        with mock.patch('sms.eskiz.templates', return_value=ESKIZ):
            r = self.client.get('/panel/sms/eskiz/')
            self.assertEqual([x['ok'] for x in r.context['rows']], [True, True, False, False])
            self.assertEqual(r.context['rows'][0]['kind'], 'debt')
            self.client.post('/panel/sms/eskiz/', {'org': self.school.pk, 'pick': ['501', '502', '503', '504'], 'kind_502': 'other'})
            self.client.post('/panel/sms/eskiz/', {'org': self.school.pk, 'pick': ['501']})      # takror qo'shilmaydi
        made = SmsTemplate.objects.filter(eskiz_id__isnull=False).order_by('eskiz_id')
        self.assertEqual([(m.eskiz_id, m.eskiz_type, m.kind, m.organization_id, m.is_active) for m in made],
                         [(501, 'service', 'debt', self.school.pk, True), (502, 'reklama', 'other', self.school.pk, True)])
        self.assertEqual(made[0].text, ESKIZ[0]['text'])
