"""O'quv markaz kurs bosqichlari: narx bosqichdan, faqat markazda (docs/markaz-bosqichlar.md)."""
from datetime import date
from importlib import import_module

from django.apps import apps as django_apps
from django.core.cache import cache
from django.test import TestCase, override_settings

from academics.models import Course, Enrollment, Group, Level
from accounts.models import Student, User
from billing.models import BillingSettings, Charge
from billing.services import group_price, price_for, recalc_current_month
from org.models import Branch, Organization, default_branch
from panel.models import AuditLog, Position, StaffProfile

FAST = override_settings(PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])
MONTH = date.today().replace(day=1)


def student(name, group, branch):
    u = User.objects.create_user(username=f's-{name}', password='x', role='student', first_name=name, last_name='T')
    return Student.objects.create(user=u, group=group, branch=branch)


def staff(username, position, branches):
    user = User.objects.create_user(username=username, password='x', role='staff')
    p = Position.objects.get(name=position)
    StaffProfile.objects.create(user=user, position=p, perms=list(p.default_perms))
    user.branches.set(branches)
    return user


@FAST
class LevelPricingTests(TestCase):
    def setUp(self):
        cache.clear()
        self.school = default_branch()
        self.org = Organization.objects.create(name='Markaz', kind='center')
        self.br = Branch.objects.create(organization=self.org, name='IELTS zone')
        BillingSettings.objects.update_or_create(organization=self.org, defaults={'monthly_price': 100_000, 'billing_start': MONTH})
        BillingSettings.objects.update_or_create(organization=self.school.organization, defaults={'monthly_price': 1_000_000, 'billing_start': MONTH})
        self.eng = Course.objects.create(organization=self.org, name='Ingliz tili', order=1)
        self.beg = Level.objects.create(course=self.eng, name='Beginner', order=1, monthly_price=295_000)
        self.upper = Level.objects.create(course=self.eng, name='Upper-Intermediate', order=5, monthly_price=345_000)
        self.max = Level.objects.create(course=self.eng, name='IELTS Max', order=8, monthly_price=545_000)
        self.cfg = BillingSettings.get(self.org)

    def test_price_order_own_then_level_then_org(self):
        g = Group.objects.create(name='Beginner 4-6 M', branch=self.br, level=self.beg)
        self.assertEqual(group_price(g, self.cfg), 295_000)                    # bosqich narxi
        g.monthly_price = 250_000
        self.assertEqual(group_price(g, self.cfg), 250_000)                    # guruhning o'z narxi ustun
        self.assertEqual(group_price(Group(name='x', branch=self.br), self.cfg), 100_000)   # bosqichsiz — tashkilot narxi

    def test_next_level_chain_ends_after_ielts_max(self):
        self.assertEqual(self.beg.next_level(), self.upper)
        self.upper.is_active = False; self.upper.save()
        self.assertEqual(self.beg.next_level(), self.max)                      # nofaol bosqich o'tkazib yuboriladi
        self.assertIsNone(self.max.next_level())                               # IELTS Max — kurs tugaydi

    def test_recalc_prices_extra_group_charges_by_their_own_group(self):
        main = Group.objects.create(name='Beginner', branch=self.br, level=self.beg)
        extra = Group.objects.create(name='Upper', branch=self.br, level=self.upper)
        s = student('Ali', main, self.br)
        Enrollment.objects.create(student=s, group=extra, joined_on=MONTH)
        Charge.objects.create(student=s, month=MONTH, base_price=1, amount=1)
        Charge.objects.create(student=s, month=MONTH, group=extra, base_price=1, amount=1)
        recalc_current_month(organization=self.org)
        self.assertEqual(Charge.objects.get(student=s, group__isnull=True).base_price, 295_000)
        self.assertEqual(Charge.objects.get(student=s, group=extra).base_price, 345_000)   # oldin 295 000 yozilib qolardi
        self.upper.monthly_price = 350_000; self.upper.save()
        recalc_current_month(group=extra)                                       # faqat shu guruh hisoblari
        self.assertEqual(Charge.objects.get(student=s, group=extra).base_price, 350_000)
        self.assertEqual(Charge.objects.get(student=s, group__isnull=True).base_price, 295_000)

    def test_school_untouched(self):
        g = Group.objects.create(name='5-A', branch=self.school)
        s = student('Maktab', g, self.school)
        self.assertEqual(price_for(s, BillingSettings.get(self.school.organization)), 1_000_000)

    def test_group_form_shows_level_only_for_center_and_recalcs(self):
        owner = staff('egasi', 'Maktab egasi', [self.school, self.br])
        self.client.login(username='egasi', password='x')
        g = Group.objects.create(name='Beginner 4-6 M', branch=self.br)
        school_g = Group.objects.create(name='5-A', branch=self.school)
        self.assertContains(self.client.get(f'/panel/sinflar/{g.pk}/'), 'Bosqich')
        self.assertNotContains(self.client.get(f'/panel/sinflar/{school_g.pk}/'), 'name="level"')
        s = student('Vali', g, self.br)
        Charge.objects.create(student=s, month=MONTH, base_price=100_000, amount=100_000)
        r = self.client.post(f'/panel/sinflar/{g.pk}/', {'branch': self.br.pk, 'name': g.name, 'year': 2026, 'level': self.beg.pk})
        self.assertEqual(r.status_code, 302)
        g.refresh_from_db()
        self.assertEqual(g.level, self.beg)
        self.assertEqual(Charge.objects.get(student=s).base_price, 295_000)     # bosqich biriktirilgach joriy oy yangilandi
        self.assertEqual(AuditLog.objects.filter(verb="Sinfni o'zgartirdi").latest('pk').details['bosqich'],
                         {'eski': '—', 'yangi': 'Ingliz tili — Beginner'})


@FAST
class CoursesPageTests(TestCase):
    def setUp(self):
        cache.clear()
        self.school = default_branch()
        self.org = Organization.objects.create(name='Markaz', kind='center')
        self.br = Branch.objects.create(organization=self.org, name='Junior')
        BillingSettings.objects.update_or_create(organization=self.org, defaults={'monthly_price': 100_000, 'billing_start': MONTH})
        self.course = Course.objects.create(organization=self.org, name='Ingliz tili')
        self.level = Level.objects.create(course=self.course, name='Beginner', order=1, monthly_price=295_000)

    def test_owner_edits_price_and_current_month_recalcs(self):
        staff('egasi', 'Maktab egasi', [self.school, self.br])
        self.client.login(username='egasi', password='x')
        page = self.client.get(f'/panel/tolovlar/kurslar/?org={self.org.pk}')
        self.assertContains(page, 'Beginner')
        self.assertContains(page, '295 000')
        g = Group.objects.create(name='Beginner 1', branch=self.br, level=self.level)
        s = student('Ali', g, self.br)
        Charge.objects.create(student=s, month=MONTH, base_price=295_000, amount=295_000)
        r = self.client.post(f'/panel/tolovlar/kurslar/{self.course.pk}/bosqich/{self.level.pk}/',
                             {'org': self.org.pk, 'name': 'Beginner', 'order': 1, 'monthly_price': 320_000, 'duration_months': 3, 'is_active': 'on'})
        self.assertEqual(r.status_code, 302)
        self.assertEqual(Charge.objects.get(student=s).base_price, 320_000)
        log = AuditLog.objects.get(verb="Bosqichni o'zgartirdi")
        self.assertEqual(log.details['narx'], {'eski': '295000', 'yangi': '320000'})

    def test_menu_link(self):
        # 03.12: sahifa faqat «To'lov sozlamalari» ichida edi — founder «Hammasi» rejimida topolmadi; endi menyuda
        staff('egasi', 'Maktab egasi', [self.school, self.br])
        self.client.login(username='egasi', password='x')
        self.assertContains(self.client.get('/panel/'), 'Kurslar va narxlar')
        self.client.get(f'/panel/maydon/?s=org-{self.school.organization_id}&next=/panel/')     # maktab tanlansa — yo'q
        self.assertNotContains(self.client.get('/panel/'), 'Kurslar va narxlar')
        self.client.get(f'/panel/maydon/?s=org-{self.org.pk}&next=/panel/')
        self.assertContains(self.client.get('/panel/'), 'Kurslar va narxlar')
        self.assertContains(self.client.get('/panel/tolovlar/'), 'href="/panel/tolovlar/kurslar/"')   # To'lovlar sahifasida tugma

    def test_sidebar_sections_by_org_kind(self):
        # 03.12 (foydalanuvchi): Galereya — faqat bog'chada, Taomnoma — markazda yo'q, markazda o'rnida «Kurslar va narxlar»
        import re
        kg = Organization.objects.create(name="Bog'cha", kind='kindergarten')
        kb = Branch.objects.create(organization=kg, name='Asosiy')
        staff('egasi', 'Maktab egasi', [self.school, self.br, kb])
        self.client.login(username='egasi', password='x')

        def side(org_id):
            self.client.get(f'/panel/maydon/?s=org-{org_id}&next=/panel/')
            html = self.client.get('/panel/').content.decode()
            return {name for name, url in (('galereya', '/panel/galereya/'), ('taomnoma', '/panel/taomnoma/'), ('kurslar', '/panel/tolovlar/kurslar/'))
                    if re.search(r'<a class="item[^"]*" href="' + re.escape(url) + '"', html)}
        self.assertEqual(side(self.org.pk), {'kurslar'})
        self.assertEqual(side(kg.pk), {'galereya', 'taomnoma'})
        self.assertEqual(side(self.school.organization_id), {'taomnoma'})

    def test_branch_head_cannot_change_prices(self):
        staff('rahbar', 'Filial rahbari', [self.br])                       # narxni faqat founder / payments.settings huquqi borlar
        self.client.login(username='rahbar', password='x')
        self.assertEqual(self.client.get('/panel/tolovlar/kurslar/').status_code, 403)
        self.assertNotContains(self.client.get('/panel/'), 'Kurslar va narxlar')


class SeedMigrationTests(TestCase):
    def test_seed_only_center_orgs_and_idempotent(self):
        seed = import_module('academics.migrations.0010_seed_center_courses').seed
        center = Organization.objects.create(name='Markaz', kind='center')
        seed(django_apps, None)
        seed(django_apps, None)                                                # takror ishga tushsa ham ikki marta yozmaydi
        self.assertFalse(Course.objects.exclude(organization=center).exists())   # maktab/bog'chaga tegmaydi
        eng = Course.objects.get(organization=center, name='Ingliz tili')
        self.assertEqual([(lv.name, int(lv.monthly_price)) for lv in eng.levels.order_by('order')][:2], [('Beginner', 295000), ('Elementary', 295000)])
        self.assertEqual(eng.levels.count(), 8)
        self.assertEqual(int(Level.objects.get(course__organization=center, name='IELTS Max').monthly_price), 545000)
        self.assertEqual(int(Level.objects.get(course__organization=center, name='CEFR').monthly_price), 495000)
        self.assertEqual(Course.objects.filter(organization=center).count(), 7)
