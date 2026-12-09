"""O'quv markaz «Kutayotganlar» (2026-12-10): guruhdan chiqarilgan oy to'liq, keyingi oydan joylanguncha hisob yo'q;
yangi kelgan joylanganda hisob boshlanish sanasidan. Ism-familiyalar — to'qima."""
from datetime import date
from unittest import mock

from django.test import TestCase

from academics.models import Group
from academics.waiting import place, send_to_waiting, waiting_qs
from accounts.models import Student, User
from billing.models import BillingSettings, Charge, Waiting
from billing.services import ensure_charges, rebuild_charges
from org.models import Branch, Organization
from panel.models import Position, StaffProfile

NOV, DEC, JAN, FEB = date(2026, 11, 1), date(2026, 12, 1), date(2027, 1, 1), date(2027, 2, 1)


class WaitingTests(TestCase):
    def setUp(self):
        self.today = date(2026, 12, 10)
        p = mock.patch('django.utils.timezone.localdate', side_effect=lambda *a: self.today)
        p.start()
        self.addCleanup(p.stop)
        self.org = Organization.objects.create(name='Sinov markaz', kind='center')
        BillingSettings.objects.update_or_create(organization=self.org, defaults={'monthly_price': 300_000, 'billing_start': NOV})
        self.br = Branch.objects.create(organization=self.org, name='Filial')
        self.g1 = Group.objects.create(name='Beginner 1', branch=self.br)
        self.g2 = Group.objects.create(name='Elementary 2', branch=self.br)

    def kid(self, group, joined=NOV):
        u = User.objects.create_user(f'k{User.objects.count()}', role=User.Role.STUDENT, first_name='Ali', last_name='Valiyev')
        return Student.objects.create(user=u, group=group, branch=self.br, joined_on=joined)

    def live(self, s):
        return [(c.month, int(c.amount)) for c in Charge.objects.filter(student=s, cancelled=False, group__isnull=True).order_by('month')]

    def remove(self, s):
        s.group = None
        s.save(update_fields=['group'])
        send_to_waiting(s, from_group='Beginner 1')

    def test_removed_month_stays_and_next_months_are_not_billed(self):
        s = self.kid(self.g1)
        ensure_charges([s.pk])
        self.remove(s)
        self.assertEqual(self.live(s), [(NOV, 300_000), (DEC, 300_000)])          # chiqarilgan oy to'liq, oldingilar ham
        self.assertEqual(Waiting.objects.get(student=s).start, JAN)
        self.assertIn(s, waiting_qs())
        self.today = date(2027, 1, 20)
        ensure_charges([s.pk])
        self.assertEqual(self.live(s), [(NOV, 300_000), (DEC, 300_000)])          # yanvar — kutishda
        self.assertEqual(place(Student.objects.get(pk=s.pk), self.g2, FEB), 'back')
        self.today = date(2027, 2, 3)
        ensure_charges([s.pk])
        self.assertEqual(self.live(s), [(NOV, 300_000), (DEC, 300_000), (FEB, 300_000)])
        self.assertNotIn(s, waiting_qs())
        w = Waiting.objects.get(student=s)
        self.assertEqual((w.start, w.end), (JAN, date(2027, 1, 31)))

    def test_place_mid_month_prorates(self):
        s = self.kid(self.g1)
        ensure_charges([s.pk])
        self.remove(s)
        self.today = date(2027, 1, 20)
        place(Student.objects.get(pk=s.pk), self.g2, date(2027, 1, 17))         # 17–31 yanvar: 15 kun
        self.assertEqual(self.live(s)[-1], (JAN, 145_000))

    def test_new_student_starts_from_given_date(self):
        u = User.objects.create_user('yangi', role=User.Role.STUDENT, first_name='Vali', last_name='Aliyev')
        s = Student.objects.create(user=u, branch=self.br)
        ensure_charges([s.pk])
        self.assertEqual(self.live(s), [])
        self.assertIn(s, waiting_qs())
        self.assertEqual(place(s, self.g1, JAN), 'new')
        s.refresh_from_db()
        self.assertEqual(s.joined_on, JAN)
        self.today = date(2027, 1, 5)
        ensure_charges([s.pk])
        self.assertEqual(self.live(s), [(JAN, 300_000)])

    def test_school_student_is_never_waiting(self):
        school = Organization.objects.create(name='Sinov maktab', kind='school')
        u = User.objects.create_user('m1', role=User.Role.STUDENT)
        Student.objects.create(user=u, branch=Branch.objects.create(organization=school, name='Asosiy'))
        self.assertEqual(waiting_qs().count(), 0)

    def test_panel_page_and_place(self):
        s = self.kid(self.g1)
        ensure_charges([s.pk])
        self.remove(s)
        boss = User.objects.create_superuser('boss', password='x')
        self.client.force_login(boss)
        r = self.client.get('/panel/kutayotganlar/')
        self.assertContains(r, 'Valiyev Ali')
        self.assertContains(r, 'guruhdan chiqarilgan</span> <span class="muted">Beginner 1</span>', html=False)
        self.assertContains(r, 'value="2027-01-01"')
        r = self.client.post('/panel/kutayotganlar/joylash/', {'ids': [s.pk], 'group': self.g2.pk, 'start': '2027-01-01'})
        self.assertRedirects(r, '/panel/kutayotganlar/')
        s.refresh_from_db()
        self.assertEqual(s.group, self.g2)
        self.assertFalse(Waiting.objects.filter(student=s).exists())        # yanvar 1 dan — kutish davri bo'sh qoldi

    def test_panel_clearing_group_sends_to_waiting(self):
        s = self.kid(self.g1)
        ensure_charges([s.pk])
        self.client.force_login(User.objects.create_superuser('boss', password='x'))
        self.client.post(f'/panel/oquvchilar/{s.pk}/tahrirlash/', {'first_name': 'Ali', 'last_name': 'Valiyev', 'group': '',
                                                               'joined_on': '2026-11-01', 'access_id': s.access_id})
        s.refresh_from_db()
        self.assertIsNone(s.group)
        self.assertEqual(Waiting.objects.get(student=s).from_group, 'Beginner 1')
        self.assertEqual(self.live(s), [(NOV, 300_000), (DEC, 300_000)])

    def test_restore_left_student_into_chosen_group(self):
        s = self.kid(self.g1)
        s.leave()
        self.client.force_login(User.objects.create_superuser('boss', password='x'))
        r = self.client.get(f'/panel/oquvchilar/{s.pk}/')
        self.assertContains(r, 'Oxirgi: Beginner 1')
        self.assertContains(r, 'Markazdan chiqarish', count=0)                 # chiqqan — tugma yo'q
        self.client.post(f'/panel/oquvchilar/{s.pk}/qaytarish/', {'group': self.g2.pk})
        s.refresh_from_db()
        self.assertEqual((s.group, s.has_left), (self.g2, False))
        self.assertContains(self.client.get(f'/panel/oquvchilar/{s.pk}/'), 'Markazdan chiqarish')
