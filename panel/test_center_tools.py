"""O'quv markaz uchun: guruhni o'chirish va panel atamalari (founder 2026-12-13)."""
from datetime import date
from unittest.mock import patch

from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse

from academics import group_delete as gd
from academics.models import Course, Enrollment, Group, Level, Subject, Teaching
from academics.test_levels import staff, student
from academics.waiting import waiting_qs
from accounts.models import User
from billing.models import BillingSettings, Charge, Payment
from billing.services import account, ensure_charges
from org.models import Branch, Organization
from panel.models import AuditLog
from panel.terms import CENTER, SCHOOL, localize, terms_for

TODAY = date(2026, 12, 15)
FAST = override_settings(PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])


@FAST
class GroupDeleteTests(TestCase):
    def setUp(self):
        cache.clear()
        p = patch('django.utils.timezone.localdate', return_value=TODAY)
        p.start()
        self.addCleanup(p.stop)
        self.org = Organization.objects.create(name='Markaz', kind='center')
        self.br = Branch.objects.create(organization=self.org, name='Filial 1')
        BillingSettings.objects.update_or_create(organization=self.org, defaults={'monthly_price': 100_000, 'billing_start': date(2026, 12, 1)})
        lvl = Level.objects.create(course=Course.objects.create(organization=self.org, name='Ingliz', order=1), name='Beginner',
                                   order=1, monthly_price=300_000)
        self.bad = Group.objects.create(name='Xato guruh', branch=self.br, level=lvl)
        self.good = Group.objects.create(name="To'g'ri guruh", branch=self.br, level=lvl)
        self.ali = student('Ali', self.bad, self.br)          # faqat shu guruhda — kutishga tushadi
        self.vali = student('Vali', self.good, self.br)       # asosiy guruhi boshqa, xato guruhda qo'shimcha
        Enrollment.objects.create(student=self.vali, group=self.bad)
        t = User.objects.create_user(username='ustoz', password='x', role='teacher')
        Teaching.objects.create(group=self.bad, teacher=t, subject=Subject.objects.create(name='Ingliz tili'))
        ensure_charges([self.ali.pk, self.vali.pk], TODAY)
        Payment.objects.create(student=self.ali, amount=300_000, method='cash')
        self.boss = staff('boss', 'Filial rahbari', [self.br])

    def test_preview_and_delete(self):
        p = gd.preview(self.bad)
        self.assertEqual({s.pk for s in p['students']}, {self.ali.pk, self.vali.pk})
        self.assertEqual([s.pk for s in p['to_waiting']], [self.ali.pk])
        self.assertEqual(p['charges_count'], 2)                     # Ali asosiy + Vali qo'shimcha
        res = gd.delete_group(self.bad)
        self.assertEqual((res['students'], res['to_waiting'], res['charges']), (2, 1, 2))
        self.assertFalse(Group.objects.filter(pk=self.bad.pk).exists())
        self.assertIn(self.ali, waiting_qs())                       # guruhsiz — «Kutayotganlar»da
        self.assertFalse(Charge.objects.filter(student=self.ali).exists())
        self.assertEqual(account(self.ali)['advance'], 300_000)     # to'lov avans bo'lib qoladi
        self.assertEqual(account(self.vali)['debt'], 300_000)       # asosiy guruh hisobi joyida
        self.assertFalse(Charge.objects.filter(student=self.vali, group__isnull=False).exists())

    def test_view_requires_confirm_and_logs(self):
        self.client.force_login(self.boss)
        url = reverse('panel:group_delete', args=[self.bad.pk])
        page = self.client.get(url)
        self.assertContains(page, 'Kutayotganlar')
        self.assertContains(page, '300')
        self.client.post(url)                                       # belgisiz — o'chmaydi
        self.assertTrue(Group.objects.filter(pk=self.bad.pk).exists())
        r = self.client.post(url, {'confirm': 'ha'})
        self.assertRedirects(r, reverse('panel:groups'))
        self.assertFalse(Group.objects.filter(pk=self.bad.pk).exists())
        self.assertEqual(AuditLog.objects.get(verb="Guruhni o'chirdi").target_label, 'Xato guruh')

    def test_school_class_cannot_be_deleted(self):
        school = Organization.objects.create(name='Maktab', kind='school')
        g = Group.objects.create(name='5-A', branch=Branch.objects.create(organization=school, name='Asosiy'))
        self.assertFalse(gd.can_delete(g))
        with self.assertRaises(gd.GroupDeleteError):
            gd.delete_group(g)

    def test_center_panel_says_guruh(self):
        self.client.force_login(self.boss)
        page = self.client.get(reverse('panel:groups'))
        self.assertContains(page, 'Guruhlar')
        self.assertContains(page, 'Guruh qo&#x27;shish')
        self.assertNotContains(page, '>Sinflar<')
        form = self.client.get(reverse('panel:student_edit', args=[self.ali.pk])).context['form']
        self.assertEqual(form.fields['group'].label, 'Guruh')


class TermsTests(TestCase):
    def test_terms(self):
        self.assertIs(terms_for({'school'}), SCHOOL)
        self.assertIs(terms_for({'school', 'center'}), SCHOOL)
        self.assertIs(terms_for({'center'}), CENTER)
        self.assertEqual(localize("Sinfni tanlang, maktabdan chiqarildi", CENTER), "Guruhni tanlang, markazdan chiqarildi")
        self.assertEqual(localize("maktab egasi", CENTER), "maktab egasi")
        self.assertEqual(localize("Sinf", SCHOOL), "Sinf")
