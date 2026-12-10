"""Dam olish kunlari: ustoz va ota-ona sahifasida tabrik, «kelmagan» emas, davomat/taomnoma to'xtaydi; faqat o'sha tashkilotda."""
from datetime import date, datetime, time
from unittest.mock import patch

from django.core.cache import cache
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone

from academics.models import Group, Lesson, Subject, Teaching
from academics.test_levels import staff, student
from accounts.child_data import child_context, presence
from accounts.models import User
from journal.views import _next_lesson_date
from meals.models import MealPlan
from org.holidays import holiday_on, notices, off_orgs
from org.models import Branch, Holiday, Organization
from org.richtext import clean, plain_of
from panel.attendance_control import lessons_on
from panel.models import AuditLog
from panel.views_core import missing_attendance

MON, DAY, WED = date(2026, 12, 7), date(2026, 12, 8), date(2026, 12, 9)      # 8-dekabr — seshanba
FAST = override_settings(PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])
GREETING = 'sizni buyuk ishlar kutmoqda'


@FAST
class HolidayTests(TestCase):
    def setUp(self):
        cache.clear()
        self.at(DAY)
        self.school = Organization.objects.create(name='Maktab A', kind='school')
        self.center = Organization.objects.create(name='Markaz B', kind='center')
        self.br, self.cbr = (Branch.objects.create(organization=o, name='Asosiy') for o in (self.school, self.center))
        self.teacher = User.objects.create_user(username='t', password='x', role='teacher', first_name='U', last_name='T')
        sub = Subject.objects.create(name='Matematika X')
        self.g = Group.objects.create(name='5-A', branch=self.br)
        self.cg = Group.objects.create(name='Guruh', branch=self.cbr)
        self.lessons = []
        for g in (self.g, self.cg):
            t = Teaching.objects.create(group=g, subject=sub, teacher=self.teacher)
            self.lessons += [Lesson.objects.create(teaching=t, weekday=w, period=1, start=time(8), end=time(8, 45)) for w in (1, 2)]
        self.ali, self.vali = student('Ali', self.g, self.br), student('Vali', self.cg, self.cbr)
        self.parent = User.objects.create_user(username='p', password='x', role='parent')
        for k in (self.ali, self.vali):
            k.parents.add(self.parent)
        self.h = Holiday.objects.create(organization=self.school, start=DAY, end=DAY, name='Konstitutsiya kuni')

    def at(self, day, hour=11):
        if hasattr(self, '_p'):
            self._p.stop()
        self._p = patch('django.utils.timezone.now', return_value=timezone.make_aware(datetime.combine(day, time(hour))))
        self._p.start()
        self.addCleanup(patch.stopall)

    # --- umumiy
    def test_only_that_org_and_day(self):
        self.assertEqual(holiday_on(self.school, DAY), self.h)
        self.assertIsNone(holiday_on(self.school, MON))
        self.assertIsNone(holiday_on(self.school, WED))
        self.assertIsNone(holiday_on(self.center, DAY))
        self.assertIsNone(holiday_on(None, DAY))
        self.assertEqual(off_orgs(), {self.school.pk})

    def test_notices_today_tomorrow_and_after(self):
        orgs = [self.school, self.center]
        n = notices(orgs)
        self.assertEqual([(x['today'], x['orgs']) for x in n], [(True, 'Maktab A')])
        self.assertIn(GREETING, n[0]['html'])
        self.assertEqual([x['today'] for x in notices(orgs, MON)], [False])
        self.assertEqual(notices(orgs, WED), [])
        self.assertEqual(notices([self.school, None])[0]['orgs'], '')        # bitta tashkilot — nomi shart emas

    def test_custom_message(self):
        self.h.message = 'Bayram muborak!'
        self.assertEqual(self.h.html, 'Bayram muborak!')

    # --- ota-ona
    def test_child_not_absent_and_no_lessons(self):
        self.assertEqual(presence(self.ali)['state'], 'off')
        self.assertEqual(presence(self.vali)['state'], 'none')               # markaz: dam olish emas, terminal yo'q — «kelmagan» ham emas
        ctx = child_context(self.ali, self.parent)
        self.assertEqual(ctx['today_lessons'], [])
        self.assertEqual(ctx['today_holiday'], self.h)
        self.assertEqual(len(ctx['days'][2]['lessons']), 1)                  # chorshanba odatdagidek
        self.assertEqual(len(child_context(self.vali, self.parent)['today_lessons']), 1)

    def test_parent_pages_show_greeting(self):
        self.client.force_login(self.parent)
        url = reverse('student_detail', args=[self.ali.pk])
        r = self.client.get(url)
        self.assertContains(r, GREETING)
        self.assertContains(r, 'Konstitutsiya kuni')
        self.assertNotContains(self.client.get(reverse('student_detail', args=[self.vali.pk])), GREETING)
        r = self.client.get(reverse('home'), follow=True)
        self.assertContains(r, GREETING)
        self.at(MON)
        r = self.client.get(url)
        self.assertContains(r, 'Ertaga dam olish kuni')
        self.assertNotContains(r, GREETING)
        self.at(WED)
        self.assertNotContains(self.client.get(url), 'Ertaga dam olish kuni')

    # --- ustoz
    def test_teacher_payload(self):
        self.client.force_login(self.teacher)
        r = self.client.get(reverse('journal:teacher_home'))
        self.assertContains(r, 'Konstitutsiya kuni')
        self.assertContains(r, GREETING)

    def test_homework_due_skips_holiday(self):
        self.at(MON)
        self.assertEqual(_next_lesson_date(self.lessons[0].teaching), WED)
        self.assertEqual(_next_lesson_date(self.lessons[2].teaching), DAY)

    # --- panel
    def test_attendance_not_expected(self):
        self.assertEqual({l.teaching.group for l in lessons_on(DAY)}, {self.cg})
        self.assertEqual({l.teaching.group for l in lessons_on(WED)}, {self.g, self.cg})
        self.assertEqual({l.teaching.group for l in missing_attendance(DAY, timezone.localtime())}, {self.cg})

    def test_dashboard_and_students(self):
        zam = staff('zam', "Zam (o'quv ishlari)", [self.br])
        zam.staff_profile.perms = list(set(zam.staff_profile.perms) | {'monitoring.view', 'students.view'})
        zam.staff_profile.save()
        self.client.force_login(zam)
        r = self.client.get(reverse('panel:dashboard'))
        self.assertTrue(r.context['day_off'])
        self.assertEqual(r.context['not_arrived'], 0)
        r = self.client.get(reverse('panel:students'))
        self.assertContains(r, 'Dam olish kuni')
        self.assertEqual(len(self.client.get(reverse('panel:students') + '?holat=kelmagan').context['page']), 0)
        self.at(WED)
        self.assertFalse(self.client.get(reverse('panel:dashboard')).context['day_off'])

    def test_meal_cycle_stops(self):
        plan = MealPlan.objects.create(organization=self.school, anchor_date=MON, anchor_day=1)
        self.assertEqual([plan.cycle_day(d) for d in (MON, DAY, WED)], [1, None, 2])

    # --- belgilash sahifasi
    def post(self, **kw):
        return self.client.post(reverse('panel:holidays'), kw)

    def login_staff(self, *branches):
        self.client.force_login(staff('z', "Zam (o'quv ishlari)", branches))

    def test_add_and_delete(self):
        self.login_staff(self.br)
        self.assertContains(self.client.get(reverse('panel:holidays')), 'Konstitutsiya kuni')
        self.post(org=[self.school.pk], start='2026-12-31', end='2027-01-02', name='Yangi yil')
        h = Holiday.objects.get(name='Yangi yil')
        self.assertEqual((h.start, h.end, h.organization), (date(2026, 12, 31), date(2027, 1, 2), self.school))
        self.assertTrue(AuditLog.objects.filter(verb='Dam olish kunini belgiladi').exists())
        self.post(action='delete', id=h.pk)
        self.assertFalse(Holiday.objects.filter(pk=h.pk).exists())

    def test_bad_input(self):
        self.login_staff(self.br)
        ok = dict(org=[self.school.pk], start='2026-12-31', name='X')
        for bad in (dict(org=[]), dict(start='abc'), dict(end='2026-12-30'), dict(name=' '), dict(start='2026-12-08'), dict(end='2027-12-30')):
            self.assertEqual(self.post(**{**ok, **bad}).status_code, 200, bad)
        self.assertEqual(Holiday.objects.count(), 1)

    def test_other_org_is_protected(self):
        self.login_staff(self.cbr)
        self.post(org=[self.school.pk], start='2026-12-31', name='X')
        self.assertEqual(self.post(action='delete', id=self.h.pk).status_code, 404)
        self.assertEqual(Holiday.objects.count(), 1)

    def test_one_branch_cannot_close_whole_org(self):
        Branch.objects.create(organization=self.center, name='Ikkinchi')
        self.login_staff(self.cbr)
        self.assertContains(self.client.get(reverse('panel:holidays')), "huquqi yo")
        self.post(org=[self.center.pk], start='2026-12-31', name='X')
        self.assertEqual(Holiday.objects.count(), 1)

    def test_rich_greeting_is_shown_and_safe(self):
        self.login_staff(self.br)
        self.post(action='edit', id=self.h.pk, org=[self.school.pk], start='2026-12-08', name='Bayram',
                  message='<p onclick="x()"><b>Aziz</b> ustozlar!</p><script>alert(1)</script><img src=x onerror=alert(2)>')
        self.h.refresh_from_db()
        self.assertEqual((self.h.name, self.h.message), ('Bayram', '<p><b>Aziz</b> ustozlar!</p>'))
        self.client.force_login(self.parent)
        r = self.client.get(reverse('student_detail', args=[self.ali.pk]))
        self.assertContains(r, '<p><b>Aziz</b> ustozlar!</p>')
        Holiday.objects.filter(pk=self.h.pk).update(message='<script>alert(7)</script>Salom')      # bazada xom matn bo'lsa ham
        self.assertNotContains(self.client.get(reverse('student_detail', args=[self.ali.pk])), 'alert(7)')
        self.client.force_login(self.teacher)
        self.assertNotContains(self.client.get(reverse('journal:teacher_home')), 'alert(7)')

    def test_headline_default_and_custom(self):
        self.login_staff(self.br)
        url = reverse('student_detail', args=[self.ali.pk])
        self.client.force_login(self.parent)
        self.assertContains(self.client.get(url), Holiday.DEFAULT_TITLE)
        self.client.force_login(User.objects.get(username='z'))
        self.post(action='edit', id=self.h.pk, org=[self.school.pk], start='2026-12-08', name='Bayram', title=' Bayram <b>muborak</b>! ')
        self.client.force_login(self.parent)
        r = self.client.get(url)
        self.assertContains(r, 'Bayram &lt;b&gt;muborak&lt;/b&gt;!')             # sarlavha — oddiy matn
        self.assertNotContains(r, Holiday.DEFAULT_TITLE)
        self.client.force_login(self.teacher)
        self.assertContains(self.client.get(reverse('journal:teacher_home')), 'muborak')

    def test_edit_changes_same_rows_together(self):
        other = Organization.objects.create(name='Maktab C', kind='school')
        obr = Branch.objects.create(organization=other, name='Asosiy')
        h2 = Holiday.objects.create(organization=other, start=DAY, end=DAY, name='Konstitutsiya kuni')
        self.login_staff(self.br, obr)
        r = self.client.get(reverse('panel:holidays') + f'?tahrir={self.h.pk}')
        self.assertEqual(r.context['form']['orgs'], [self.school.pk, other.pk])
        self.post(action='edit', id=self.h.pk, org=[self.school.pk, other.pk], start='2026-12-08', end='2026-12-09', name='Yangi', message='Salom')
        for h in (self.h, h2):
            h.refresh_from_db()
            self.assertEqual((h.name, h.end, h.message), ('Yangi', WED, 'Salom'))
        self.post(action='edit', id=self.h.pk, org=[other.pk], start='2026-12-08', name='Boshqa')          # bittasi olib tashlangan
        self.h.refresh_from_db(), h2.refresh_from_db()
        self.assertEqual((self.h.name, h2.name, Holiday.objects.count()), ('Yangi', 'Boshqa', 2))

    def test_edit_is_scoped_and_long_text_refused(self):
        self.login_staff(self.br)
        ok = dict(action='edit', id=self.h.pk, org=[self.school.pk], start='2026-12-08', name='X')
        self.assertEqual(self.post(**ok, message='a' * 2001).status_code, 200)
        self.assertEqual(self.post(**ok, message='<b>' * 9000).status_code, 200)
        self.assertEqual(self.post(**{**ok, 'id': 'abc'}).status_code, 404)
        self.h.refresh_from_db()
        self.assertEqual(self.h.name, 'Konstitutsiya kuni')
        self.assertEqual(self.post(**ok, message='a' * 2000).status_code, 302)
        self.client.force_login(staff('m', "Zam (o'quv ishlari)", [self.cbr]))
        self.assertEqual(self.post(**ok).status_code, 404)

    def test_needs_permission(self):
        self.client.force_login(self.teacher)
        self.assertNotEqual(self.client.get(reverse('panel:holidays')).status_code, 200)


class RichTextTests(SimpleTestCase):
    def test_clean(self):
        for raw, want in (
            ('', ''), ('<p><br></p>', ''), ('<b> </b>', ''), ('Salom', 'Salom'), ('a\nb', 'a<br>b'), ('3 < 5 & 7', '3 &lt; 5 &amp; 7'),
            ('<strong>A</strong><em>B</em><u>C</u>', '<b>A</b><i>B</i><u>C</u>'),
            ('<div>bir</div><div>ikki</div>', '<p>bir</p><p>ikki</p>'), ('<p>bir<p>ikki', '<p>bir</p><p>ikki</p>'),
            ('<ul><li>a<li>b</ul>', '<ul><li>a</li><li>b</li></ul>'), ('<li>a', 'a'),
            ('<a href="javascript:x">h</a>', 'h'), ('<b style="x" onmouseover="y">q</b>', '<b>q</b>'),
            ('<svg><b>x</b></svg>y', 'y'), ('<style>p{}</style>z', 'z'), ('x<script>bad', 'x'), ('<b>ochiq', '<b>ochiq</b>'),
            ('&lt;script&gt;', '&lt;script&gt;'), ('<p>a</p><p><br></p>', '<p>a</p>'),
        ):
            self.assertEqual(clean(raw), want, raw)
            self.assertEqual(clean(clean(raw)), want, raw)          # qayta tozalash o'zgartirmaydi

    def test_plain(self):
        self.assertEqual(plain_of('<p>Aziz <b>ota</b></p><p>ona &amp; ustoz</p>'), 'Aziz ota ona & ustoz')
