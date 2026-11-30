"""Ota-ona telefonini boshqa ota-onaning raqamiga o'zgartirish — so'rab, birlashtirish (opa-singillar bitta ota-onada)."""
from django.test import TestCase

from accounts.models import Student, User
from academics.models import Group
from tgbot.models import TelegramLink

from .models import AuditLog
from .tests import FAST, make_staff


@FAST
class ParentMergeTests(TestCase):
    def setUp(self):
        make_staff('dir', 'Direktor')
        self.client.login(username='dir', password='x')
        g = Group.objects.create(name='5-A')
        self.a = User.objects.create(username='pa', role='parent', first_name='Alisher', phone='+998 90 111-11-11')
        self.b = User.objects.create(username='pb', role='parent', first_name='Alisher aka', phone='+998 93 222-22-22')
        self.muhlisa = Student.objects.create(user=User.objects.create(username='s1', role='student', last_name='Tohirjanova', first_name='Muhlisa'), group=g)
        self.sister = Student.objects.create(user=User.objects.create(username='s2', role='student', last_name='Tohirjanova', first_name='Madina'), group=g)
        self.muhlisa.parents.add(self.a)
        self.sister.parents.add(self.b)
        TelegramLink.objects.create(user=self.a, chat_id=555)

    def edit(self, **extra):
        return self.client.post(f'/panel/ota-onalar/{self.a.pk}/tahrirlash/', {'first_name': 'Alisher', 'last_name': '',
                                                                               'phone': '93 222 22 22', **extra})

    def test_asks_then_merges(self):
        r = self.edit()
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'Ha, birlashtirish')
        self.assertContains(r, 'Madina')
        self.assertEqual(list(self.muhlisa.parents.all()), [self.a])          # hali hech narsa o'zgarmadi
        r = self.edit(merge=self.b.pk)
        self.assertRedirects(r, f'/panel/ota-onalar/{self.b.pk}/', fetch_redirect_response=False)
        self.assertEqual(set(self.b.children.all()), {self.muhlisa, self.sister})
        self.a.refresh_from_db()
        self.assertFalse(self.a.is_active)
        self.assertEqual(TelegramLink.objects.get(chat_id=555).user, self.b)
        self.assertTrue(AuditLog.objects.filter(verb='Ota-onalarni birlashtirdi').exists())

    def test_wrong_confirmation_does_not_merge(self):
        self.edit(merge='999999')
        self.assertEqual(list(self.muhlisa.parents.all()), [self.a])

    def test_student_or_admin_number_still_rejected(self):
        User.objects.create(username='root', is_superuser=True, phone='+998 99 000-00-00')
        r = self.client.post(f'/panel/ota-onalar/{self.a.pk}/tahrirlash/', {'first_name': 'A', 'phone': '99 000 00 00'})
        self.assertContains(r, 'Bu raqam boshqa hisobda')
