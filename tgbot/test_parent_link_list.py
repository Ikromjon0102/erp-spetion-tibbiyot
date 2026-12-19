"""Ota-onalarni botga ulash (2026-12-20): ulanmaganlar ro'yxati (panel + «Mening sinfim») va yo'riqnoma."""
from django.core.cache import cache
from django.test import TestCase, override_settings

from academics.models import Group
from accounts.models import Student, User
from org.models import Branch, Organization
from tgbot.models import TelegramLink


@override_settings(PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'], BOT_USERNAME='test_bot')
class ParentLinkListTests(TestCase):
    def setUp(self):
        cache.clear()
        b = Branch.objects.create(organization=Organization.objects.create(name='Maktab', kind='school'), name='Asosiy')
        self.head = User.objects.create_user('head', password='x', role='teacher')
        self.cls = Group.objects.create(name='5-A', branch=b, class_teacher=self.head)
        self.kids = []
        for i in range(3):
            s = Student.objects.create(user=User.objects.create_user(f'k{i}', role='student', first_name=f'Bola{i}', last_name='Test'),
                                       group=self.cls, branch=b)
            s.parents.add(User.objects.create_user(f'p{i}', role='parent', phone=f'90111223{i}'))
            self.kids.append(s)
        TelegramLink.objects.create(user=self.kids[0].parents.first(), chat_id=111)

    def test_class_page_counts_and_filters_unlinked(self):
        self.client.login(username='head', password='x')
        r = self.client.get(f'/ustoz/sinf/{self.cls.pk}/')
        self.assertEqual(r.context['summary']['tg'], 1)
        self.assertContains(r, 'https://t.me/test_bot')                       # yo'riqnomada bot havolasi
        self.assertEqual({x['s'].pk: x['tg'] for x in r.context['rows']}, {self.kids[0].pk: True, self.kids[1].pk: False, self.kids[2].pk: False})
        r = self.client.get(f'/ustoz/sinf/{self.cls.pk}/?tg=0')
        self.assertEqual({x['s'].pk for x in r.context['rows']}, {self.kids[1].pk, self.kids[2].pk})

    def test_panel_list_filter_and_dashboard_card(self):
        self.client.force_login(User.objects.create_superuser('boss', password='x'))
        r = self.client.get('/panel/oquvchilar/?holat=telegramsiz')
        self.assertEqual({row['s'].pk for row in r.context['rows']}, {self.kids[1].pk, self.kids[2].pk})
        self.assertContains(r, 'Ota-onalarga yo\'riqnoma')
        r = self.client.get('/panel/?kunlik=1')
        self.assertEqual(r.context['tg_card'], {'linked': 1, 'total': 3})
        self.assertContains(r, '?holat=telegramsiz')
