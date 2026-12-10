"""O'quv markaz: bosqichni yakunlash — ustoz belgilaydi, rahbar tasdiqlaydi; narx keyingi oydan (docs/markaz-bosqichlar.md)."""
from datetime import date
from unittest.mock import patch

from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse

from academics import stages as st
from academics.models import Course, Enrollment, Group, Level, StageFinish, Subject, Teaching
from academics.test_levels import staff, student
from accounts.models import Student, User
from billing.models import BillingSettings, Charge, Discount, StudentDiscount
from billing.services import ensure_charges, rebuild_charges, recalc_current_month
from org.models import Branch, Organization
from panel.models import AuditLog

DEC, JAN = date(2026, 12, 1), date(2027, 1, 1)
TODAY = date(2026, 12, 20)
FAST = override_settings(PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])


@FAST
class Base(TestCase):
    def setUp(self):
        cache.clear()
        p = patch('django.utils.timezone.localdate', return_value=TODAY)
        p.start()
        self.addCleanup(p.stop)
        self.org = Organization.objects.create(name='Markaz', kind='center')
        self.br = Branch.objects.create(organization=self.org, name='Filial 1')
        self.br2 = Branch.objects.create(organization=self.org, name='Filial 2')
        BillingSettings.objects.update_or_create(organization=self.org, defaults={'monthly_price': 100_000, 'billing_start': DEC})
        eng = Course.objects.create(organization=self.org, name='Ingliz', order=1)
        self.inter = Level.objects.create(course=eng, name='Intermediate', order=4, monthly_price=295_000)
        self.upper = Level.objects.create(course=eng, name='Upper-Intermediate', order=5, monthly_price=345_000)
        self.junior = Level.objects.create(course=Course.objects.create(organization=self.org, name='Junior', order=2), name='Junior',
                                           order=1, monthly_price=295_000)
        self.g = Group.objects.create(name='Intermediate 4-6 M', branch=self.br, level=self.inter, stage_started_on=date(2026, 9, 25))
        self.same = Group.objects.create(name='Intermediate juft', branch=self.br, level=self.inter)
        self.ali, self.vali, self.gani = (student(n, self.g, self.br) for n in ('Ali', 'Vali', 'Gani'))
        self.boss = staff('boss', 'Filial rahbari', [self.br])

    def mark(self, group=None, **results):
        f = st.open_finish(group or self.g, create=True)
        st.save_marks(f, {getattr(self, k).pk: v if isinstance(v, dict) else {'result': v} for k, v in results.items()})
        return f

    def approve(self, f, after='next', **kw):
        kw.setdefault('allowed_targets', [self.same])
        return st.approve(f.pk, self.boss, after=after, **kw)

    def charges(self, s, month):
        ensure_charges([s.pk], month)
        return sorted(int(c.amount) for c in Charge.objects.filter(student=s, month=month, cancelled=False))

    def all_passed(self):
        return self.mark(ali='passed', vali='passed', gani='passed')


class DateTests(Base):
    def test_end_progress_state(self):
        self.assertEqual(st.ends_on(self.g), date(2026, 12, 24))
        self.assertEqual(st.progress(self.g), '3-oy / 3')
        self.assertEqual(st.state_of(self.g), 'soon')
        self.assertEqual(st.state_of(self.g, today=date(2026, 12, 25)), 'over')
        self.assertEqual(st.state_of(self.g, today=date(2026, 11, 1)), 'going')
        self.assertEqual(st.state_of(self.same), 'nodate')
        self.assertEqual(st.add_months(date(2026, 11, 30), 3), date(2027, 2, 28))

    def test_name_suggestion(self):
        self.assertEqual(st.suggest_name(self.g, self.upper), 'Upper-Intermediate 4-6 M')
        self.g.name = 'IELTS ertalab'
        self.assertEqual(st.suggest_name(self.g, self.upper), 'IELTS ertalab')

    def test_default_after(self):
        self.assertEqual(st.default_after(self.g), 'next')
        self.assertEqual(st.default_after(Group(level=self.upper)), 'finish')      # zanjir oxiri
        self.assertEqual(st.default_after(Group(level=self.junior)), 'same')       # bitta bosqichli kurs


class ApproveTests(Base):
    def test_next_level_price_starts_next_month(self):
        self.approve(self.all_passed(), name='Upper-Intermediate 4-6 M')
        self.g.refresh_from_db()
        self.assertEqual((self.g.level, self.g.name, self.g.stage_started_on), (self.upper, 'Upper-Intermediate 4-6 M', TODAY))
        self.assertEqual(self.charges(self.ali, DEC), [295_000])
        recalc_current_month(group=self.g)                       # guruh tahrirlansa ham joriy oy eski narxda qoladi
        rebuild_charges(self.ali)
        self.assertEqual(self.charges(self.ali, DEC), [295_000])
        self.assertEqual(self.charges(self.ali, JAN), [345_000])

    def test_student_added_after_approval_pays_old_price_this_month(self):
        self.approve(self.all_passed())
        new = student('Yangi', self.g, self.br)
        self.assertEqual(self.charges(new, DEC), [295_000])
        self.assertEqual(self.charges(new, JAN), [345_000])

    def test_discount_is_kept(self):
        d = Discount.objects.create(name='Aka-uka', percent=10, organization=self.org)
        StudentDiscount.objects.create(student=self.ali, discount=d, valid_from=DEC)
        self.approve(self.all_passed())
        self.assertEqual(self.charges(self.ali, JAN), [310_500])

    def test_group_own_price_stays_unless_removed(self):
        self.g.monthly_price = 250_000
        self.g.save()
        self.approve(self.all_passed(), own_price_off=True)
        self.assertEqual(self.charges(self.ali, DEC), [250_000])
        self.assertEqual(self.charges(self.ali, JAN), [345_000])

    def test_two_stages_in_a_row_keep_history(self):
        self.approve(self.all_passed())
        lv = Level.objects.create(course=self.upper.course, name='Advanced', order=6, monthly_price=395_000)
        with patch('django.utils.timezone.localdate', return_value=date(2027, 3, 20)):
            self.g.refresh_from_db()
            self.approve(self.all_passed(), today=date(2027, 3, 20))
        self.g.refresh_from_db()
        self.assertEqual(self.g.level, lv)
        Charge.objects.all().delete()
        ensure_charges([self.ali.pk], date(2027, 4, 5))
        got = {c.month.month: int(c.amount) for c in Charge.objects.filter(student=self.ali)}
        self.assertEqual(got, {12: 295_000, 1: 345_000, 2: 345_000, 3: 345_000, 4: 395_000})

    def test_repeat_moves_to_same_level_group_without_double_charge(self):
        f = self.mark(ali='passed', vali={'result': 'repeat', 'target_id': self.same.pk}, gani='passed')
        self.approve(f)
        self.vali.refresh_from_db()
        self.assertEqual(self.vali.group, self.same)
        self.assertEqual(self.charges(self.vali, DEC), [295_000])
        self.assertEqual(self.charges(self.vali, JAN), [295_000])          # qayta o'qiydi — eski bosqich narxi

    def test_repeat_of_extra_group_is_not_charged_twice(self):
        main = Group.objects.create(name='Junior 1', branch=self.br, level=self.junior)
        s = student('Ikki', main, self.br)
        Enrollment.objects.create(student=s, group=self.g, joined_on=DEC)
        self.assertEqual(self.charges(s, DEC), [295_000, 295_000])
        f = self.all_passed()
        st.save_marks(f, {s.pk: {'result': 'repeat', 'target_id': self.same.pk}})
        self.approve(f)
        s.refresh_from_db()
        self.assertEqual(s.group, main)
        self.assertEqual(self.charges(s, DEC), [295_000, 295_000])
        self.assertEqual(self.charges(s, JAN), [295_000, 295_000])
        self.assertIn(s, st.students_of(self.same))
        self.assertNotIn(s, st.students_of(self.g))

    def test_repeat_needs_allowed_target(self):
        other = Group.objects.create(name='Upper', branch=self.br, level=self.upper)
        f = self.mark(ali='passed', vali={'result': 'repeat', 'target_id': other.pk}, gani='passed')
        with self.assertRaisesMessage(st.StageError, "qaysi guruhda qayta o'qishini tanlang"):
            self.approve(f, allowed_targets=[self.same, other])
        self.g.refresh_from_db()
        self.assertEqual(self.g.level, self.inter)

    def test_repeat_into_new_group(self):
        f = self.mark(ali='passed', vali={'result': 'repeat', 'target_new': True}, gani='passed')
        with self.assertRaises(st.StageError):
            self.approve(f, new_group='INTERMEDIATE JUFT')                 # nom band
        self.approve(f, new_group='Intermediate qayta')
        self.vali.refresh_from_db()
        self.assertEqual((self.vali.group.name, self.vali.group.level), ('Intermediate qayta', self.inter))

    def test_left_student_leaves_and_pays_this_month_only(self):
        self.approve(self.mark(ali='passed', vali='left', gani='passed'))
        self.vali.refresh_from_db()
        self.assertTrue(self.vali.has_left)
        self.assertFalse(self.vali.graduated)                              # tashlab ketgan — «bitirgan» emas
        self.assertEqual(self.charges(self.vali, DEC), [295_000])
        self.assertEqual(self.charges(self.vali, JAN), [])

    def test_left_student_with_another_course_stays(self):
        math = Group.objects.create(name='Junior 1', branch=self.br, level=self.junior)
        Enrollment.objects.create(student=self.vali, group=math, joined_on=DEC)
        self.assertEqual(self.charges(self.vali, DEC), [295_000, 295_000])
        self.approve(self.mark(ali='passed', vali='left', gani='passed'))
        self.vali.refresh_from_db()
        self.assertFalse(self.vali.has_left)
        self.assertEqual(self.vali.group, math)
        self.assertEqual(self.charges(self.vali, DEC), [295_000, 295_000])
        self.assertEqual(self.charges(self.vali, JAN), [295_000])          # faqat qolgan kursi

    def test_same_level_restarts_and_keeps_everyone(self):
        self.approve(self.mark(ali='passed', vali='repeat', gani='left'), after='same')
        self.g.refresh_from_db()
        self.assertEqual((self.g.level, self.g.stage_started_on), (self.inter, TODAY))
        self.assertEqual({s.pk for s in st.students_of(self.g)}, {self.ali.pk, self.vali.pk})

    def test_finish_course(self):
        self.g.level = self.upper
        self.g.save()
        f = self.all_passed()
        with self.assertRaises(st.StageError):
            self.approve(f, after='next')                                  # keyingi bosqich yo'q
        self.approve(f, after='finish')
        self.assertEqual(st.students_of(self.g), [])
        self.assertEqual(self.charges(self.ali, JAN), [])
        self.ali.refresh_from_db()
        self.assertTrue(self.ali.graduated)                                # kursni bitirdi (2026-12-10)
        self.assertEqual(self.ali.left_group_name, self.g.name)
        self.ali.restore(self.g)                                           # qaytarilsa — belgi tozalanadi
        self.assertEqual(self.ali.left_reason, '')

    def test_finish_course_mixed_results(self):
        self.g.level = self.upper
        self.g.save()
        self.approve(self.mark(ali='passed', vali='left', gani='passed'), after='finish')
        for s in (self.ali, self.vali, self.gani):
            s.refresh_from_db()
        self.assertEqual([s.graduated for s in (self.ali, self.vali, self.gani)], [True, False, True])
        self.assertTrue(self.vali.has_left)

    def test_all_must_be_marked_and_only_once(self):
        f = self.mark(ali='passed', vali='passed')
        with self.assertRaisesMessage(st.StageError, 'belgilanmagan'):
            self.approve(f)
        f = self.all_passed()
        self.approve(f)
        with self.assertRaisesMessage(st.StageError, 'allaqachon'):
            self.approve(f)

    def test_manual_level_change_drops_stale_draft(self):
        f = self.all_passed()
        self.g.level = self.upper
        self.g.save()
        with self.assertRaises(st.StageError):
            self.approve(f)
        self.assertIsNone(st.open_finish(self.g))

    def test_failure_rolls_everything_back(self):
        """Oxirgi o'quvchida xato chiqsa — guruh ham, oldingi o'quvchilar ham o'zgarmaydi."""
        with patch('academics.stages._move', side_effect=st.StageError('x')):
            with self.assertRaises(st.StageError):
                self.approve(self.mark(ali='left', vali={'result': 'repeat', 'target_id': self.same.pk}, gani='passed'))
        self.g.refresh_from_db()
        self.ali.refresh_from_db()
        self.assertEqual(self.g.level, self.inter)
        self.assertFalse(self.ali.has_left)


class PageTests(Base):
    def setUp(self):
        super().setUp()
        self.teacher = User.objects.create_user(username='ustoz', password='x', role='teacher', first_name='U', last_name='Z')
        Teaching.objects.create(group=self.g, teacher=self.teacher, subject=Subject.objects.create(name='Ingliz tili'))
        self.turl, self.purl = reverse('journal:stage', args=[self.g.pk]), reverse('panel:stage', args=[self.g.pk])

    def post_marks(self, **over):
        data = {f'r_{s.pk}': 'passed' for s in (self.ali, self.vali, self.gani)}
        return {**data, **over}

    def test_teacher_sends_then_boss_approves(self):
        self.client.force_login(self.teacher)
        self.assertContains(self.client.get(reverse('journal:teacher_home')), self.turl)
        self.client.post(self.turl, {f'r_{self.ali.pk}': 'passed', 'action': 'send'})
        self.assertEqual(st.open_finish(self.g).status, 'draft')           # hammasi belgilanmagan
        self.client.post(self.turl, self.post_marks(**{f'b_{self.ali.pk}': '6,5', 'action': 'send'}))
        f = st.open_finish(self.g)
        self.assertEqual((f.status, f.sent_by), ('sent', self.teacher))
        self.assertEqual(float(f.results.get(student=self.ali).score), 6.5)
        self.client.post(self.turl, self.post_marks(**{f'r_{self.ali.pk}': 'left', 'action': 'save'}))
        self.assertEqual(f.results.get(student=self.ali).result, 'passed')   # yuborilgach o'zgarmaydi
        self.g.refresh_from_db()
        self.assertEqual(self.g.level, self.inter)                         # rahbarsiz hech narsa o'zgarmaydi

        self.client.force_login(self.boss)
        self.assertContains(self.client.get(reverse('panel:dashboard')), 'tasdiqlash kutmoqda')
        self.assertContains(self.client.get(reverse('panel:stages')), 'Tasdiqlash')
        self.assertContains(self.client.get(self.purl), 'Upper-Intermediate 4-6 M')
        r = self.client.post(self.purl, self.post_marks(action='approve', after='next', name='Upper 4-6', started_on='2026-12-25'))
        self.assertRedirects(r, reverse('panel:stages'))
        self.g.refresh_from_db()
        self.assertEqual((self.g.level, self.g.name, self.g.stage_started_on), (self.upper, 'Upper 4-6', date(2026, 12, 25)))
        self.assertTrue(AuditLog.objects.filter(verb='Guruh bosqichini tasdiqladi').exists())

    def test_boss_returns_to_teacher(self):
        f = self.all_passed()
        st.send(f, self.teacher)
        self.client.force_login(self.boss)
        self.client.post(self.purl, self.post_marks(action='return', reason='Balini yozing'))
        self.client.force_login(self.teacher)
        self.assertContains(self.client.get(self.turl), 'Balini yozing')

    def test_error_keeps_marks(self):
        self.client.force_login(self.boss)
        r = self.client.post(self.purl, self.post_marks(**{f'r_{self.vali.pk}': 'repeat', f'g_{self.vali.pk}': '', 'action': 'approve', 'after': 'next'}))
        self.assertContains(r, "qaysi guruhda qayta o&#x27;qishini tanlang")
        self.assertEqual(st.open_finish(self.g).results.get(student=self.vali).result, 'repeat')
        r = self.client.post(self.purl, self.post_marks(**{f'b_{self.ali.pk}': '500', 'action': 'save'}))
        self.assertContains(r, 'Ball noto')

    def test_access(self):
        stranger = User.objects.create_user(username='boshqa', password='x', role='teacher')
        self.client.force_login(stranger)
        self.assertEqual(self.client.get(self.turl).status_code, 404)
        self.client.force_login(staff('boss2', 'Filial rahbari', [self.br2]))
        self.assertEqual(self.client.get(self.purl).status_code, 404)       # boshqa filial guruhi
        self.client.force_login(staff('rec', 'Reception', [self.br]))
        self.assertEqual(self.client.get(self.purl).status_code, 200)       # ko'radi, tasdiqlay olmaydi
        self.assertEqual(self.client.post(self.purl, self.post_marks(action='approve', after='next')).status_code, 403)

    def test_teacher_cannot_open_early_or_choose_target(self):
        self.client.force_login(self.teacher)
        self.client.post(self.turl, self.post_marks(**{f'r_{self.ali.pk}': 'repeat', f'g_{self.ali.pk}': str(self.same.pk), 'action': 'save'}))
        self.assertIsNone(st.open_finish(self.g).results.get(student=self.ali).target_id)
        StageFinish.objects.all().delete()
        self.g.stage_started_on = date(2026, 12, 1)
        self.g.save()
        self.assertRedirects(self.client.get(self.turl), reverse('journal:teacher_home'))

    def test_bulk_dates_and_school_has_no_stages(self):
        self.client.force_login(self.boss)
        self.client.post(reverse('panel:stages'), {f's_{self.same.pk}': '2026-12-10', f'm_{self.same.pk}': '4', f's_{self.g.pk}': 'xato'})
        self.same.refresh_from_db()
        self.g.refresh_from_db()
        self.assertEqual((self.same.stage_started_on, self.same.stage_months), (date(2026, 12, 10), 4))
        self.assertEqual(self.g.stage_started_on, date(2026, 9, 25))
        school = Branch.objects.create(organization=Organization.objects.create(name='Maktab 2', kind='school'), name='A')
        self.client.force_login(staff('dir', 'Direktor', [school]))
        self.assertEqual(self.client.get(reverse('panel:stages')).status_code, 404)
        self.assertNotContains(self.client.get(reverse('panel:groups')), 'Bosqichlar')

    def test_graduates_list_in_panel(self):
        self.g.level = self.upper
        self.g.save()
        self.approve(self.mark(ali='passed', vali='left', gani='passed'), after='finish')
        self.client.force_login(staff('boss3', 'Filial rahbari', [self.br]))
        url = reverse('panel:students')
        r = self.client.get(url, {'holat': 'bitirgan'})
        names = {x['s'].pk for x in r.context['rows']}
        self.assertEqual(names, {self.ali.pk, self.gani.pk})                    # tashlab ketgan Vali — faqat «Chiqqanlar»da
        self.assertContains(r, 'Kursni bitirganlar')
        self.assertEqual(len(self.client.get(url, {'holat': 'chiqqan'}).context['rows']), 3)
        self.assertContains(self.client.get(reverse('panel:student', args=[self.ali.pk])), 'Kursni bitirgan')
