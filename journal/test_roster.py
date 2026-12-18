"""O'quv markaz ustozi o'z guruhi ro'yxatini shakllantiradi (vaqtinchalik bo'lim, journal/roster.py)."""
from datetime import timedelta

from django.test import TestCase, override_settings
from django.utils import timezone

from academics.enrollment import member_ids, student_group_ids
from academics.models import Enrollment, Group, Subject, Teaching
from accounts.models import Student, User
from billing.models import BillingSettings, Charge
from org.models import Branch, Organization

FAST = override_settings(PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])
OPEN = override_settings(TEACHER_ROSTER_UNTIL=(timezone.localdate() + timedelta(days=3)).isoformat())


def due(price):
    """Bugun qo'shilgan o'quvchining shu oydagi summasi (kelgan kundan oy oxirigacha, kalendar kun bo'yicha)."""
    import calendar
    from billing.services import prorate
    today = timezone.localdate()
    total = calendar.monthrange(today.year, today.month)[1]
    return int(prorate(price, total - today.day + 1, total))


@FAST
@OPEN
class RosterTests(TestCase):
    def setUp(self):
        self.org = Organization.objects.create(name="O'quv markaz", kind='center')
        self.branch = Branch.objects.create(organization=self.org, name='Markaz')
        cfg = BillingSettings.get(self.org)
        cfg.monthly_price, cfg.billing_start = 295_000, timezone.localdate().replace(day=1)
        cfg.save()
        self.teacher = User.objects.create(username='t', role='teacher', first_name='Samandar')
        self.teacher.set_password('x')
        self.teacher.save()
        self.eng = Group.objects.create(name='Beginner 1-3 M', branch=self.branch)
        self.ielts = Group.objects.create(name='IELTS 3-5 T', branch=self.branch, monthly_price=495_000)
        self.math = Group.objects.create(name='Matematika 2-4 T', branch=self.branch)
        Teaching.objects.create(teacher=self.teacher, subject=Subject.objects.create(name='Ingliz tili'), group=self.eng)
        Teaching.objects.create(teacher=self.teacher, subject=Subject.objects.create(name='IELTS'), group=self.ielts)
        Teaching.objects.create(subject=Subject.objects.create(name='Matematika'), group=self.math)   # boshqa ustoz
        self.client.login(username='t', password='x')

    def add(self, group, last='Valiyev', first='Ali', phone='90 111 22 33', **extra):
        return self.client.post(f'/ustoz/oquvchilar/{group.pk}/yangi/', {'last_name': last, 'first_name': first, 'phone': phone, **extra})

    def test_teacher_home_lists_assigned_groups_without_schedule(self):
        # Markazda dars jadvali kiritilmagan — «Guruhlarim» baribir biriktirilgan guruhlarni ko'rsatadi (03.12 muammo)
        school = self.client.get('/ustoz/').context['school']
        groups = {g['name']: g for g in school['groups']}
        self.assertEqual(set(groups), {'Beginner 1-3 M', 'IELTS 3-5 T'})       # boshqa ustozning guruhi yo'q
        self.assertEqual(groups['IELTS 3-5 T']['subjects'], ['IELTS'])
        self.assertEqual(groups['Beginner 1-3 M']['url'], f'/ustoz/oquvchilar/{self.eng.pk}/')

    def test_kindergarten_teacher_sees_own_group(self):
        # 03.12: bog'chada dars jadvali yo'q — tarbiyachi «Guruhlarim»da o'z guruhini ko'rishi kerak (ro'yxat tahriri yo'q)
        kg = Organization.objects.create(name="Bog'cha", kind='kindergarten')
        kb = Branch.objects.create(organization=kg, name='Asosiy')
        g = Group.objects.create(name='1-guruh (2 yoshli)', branch=kb)
        Teaching.objects.create(teacher=self.teacher, subject=Subject.objects.create(name='Tarbiya'), group=g)
        self.teacher.branches.add(kb)
        groups = {x['name']: x for x in self.client.get('/ustoz/').context['school']['groups']}
        self.assertEqual(set(groups), {'Beginner 1-3 M', 'IELTS 3-5 T', '1-guruh (2 yoshli)'})
        # 18.12: tarbiyachi guruh sahifasini (bolalar va ota-ona telefonlari) ochadi
        self.assertEqual((groups['1-guruh (2 yoshli)']['org'], groups['1-guruh (2 yoshli)']['url']), (kg.pk, f'/ustoz/sinf/{g.pk}/'))
        self.test_teacher_page_script_is_valid_javascript()

    def test_teacher_page_script_is_valid_javascript(self):
        # 03.12: shablondagi apostrof JS satrini yopib, butun ustoz sahifasini (pastki tugmalar ham) ishdan chiqargan edi
        import re, shutil, subprocess, tempfile, unittest
        node = shutil.which('node')
        if not node:
            raise unittest.SkipTest("node yo'q")
        html = self.client.get('/ustoz/').content.decode()
        for code in re.findall(r'<script(?![^>]*src)(?![^>]*json)[^>]*>(.*?)</script>', html, re.S):
            with tempfile.NamedTemporaryFile('w', suffix='.js', delete=False, encoding='utf-8') as f:
                f.write(code)
            r = subprocess.run([node, '--check', f.name], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr[:500])

    def test_add_creates_student_parent_and_charge(self):
        r = self.add(self.eng)
        self.assertEqual(r.status_code, 302)
        s = Student.objects.get(user__last_name='Valiyev')
        self.assertEqual((s.group, s.branch), (self.eng, self.branch))
        parent = s.parents.get()
        self.assertEqual(parent.phone_digits, '998901112233')
        self.assertTrue(parent.check_password('2233'))                 # birinchi parol — oxirgi 4 raqam
        self.assertEqual(Charge.objects.get(student=s).amount, due(295_000))
        page = self.client.get(f'/ustoz/oquvchilar/{self.eng.pk}/')
        self.assertContains(page, 'Valiyev Ali')

    def test_same_child_in_second_group_is_enrolled_not_duplicated(self):
        self.add(self.eng)
        self.add(self.ielts, last='valiyev', first='ali ', phone='+998901112233')
        self.assertEqual(Student.objects.count(), 1)
        s = Student.objects.get()
        self.assertEqual(student_group_ids(s), {self.eng.pk, self.ielts.pk})
        self.assertEqual(sorted(int(c.amount) for c in Charge.objects.filter(student=s)), [due(295_000), due(495_000)])
        self.add(self.ielts)                                             # yana — o'zgarmaydi
        self.assertEqual(Enrollment.objects.count(), 1)

    def test_bad_phone_rejected(self):
        r = self.add(self.eng, phone='12345')
        self.assertEqual(r.status_code, 200)
        self.assertFalse(Student.objects.exists())

    def test_edit_name_and_phone(self):
        self.add(self.eng)
        s = Student.objects.get()
        r = self.client.post(f'/ustoz/oquvchilar/{self.eng.pk}/{s.pk}/', {'last_name': 'Valiyeva', 'first_name': 'Aziza',
                                                                           'phone': '93 000 11 22'})
        self.assertEqual(r.status_code, 302)
        s.refresh_from_db()
        s.user.refresh_from_db()
        self.assertEqual(s.user.get_full_name(), 'Aziza Valiyeva')
        self.assertEqual([p.phone_digits for p in s.parents.all()], ['998930001122'])

    def test_move_primary_updates_month_price(self):
        self.add(self.eng)
        s = Student.objects.get()
        self.client.post(f'/ustoz/oquvchilar/{self.eng.pk}/{s.pk}/otkazish/', {'to': self.ielts.pk})
        s.refresh_from_db()
        self.assertEqual(s.group, self.ielts)
        c = Charge.objects.get(student=s)
        self.assertEqual((int(c.amount), c.cancelled), (due(495_000), False))   # joriy oy yangi guruh narxida (kelgan kundan)

    def test_move_extra_group(self):
        self.add(self.eng)
        s = Student.objects.get()
        self.add(self.ielts)
        self.client.post(f'/ustoz/oquvchilar/{self.ielts.pk}/{s.pk}/otkazish/', {'to': self.math.pk})
        self.assertEqual(student_group_ids(s), {self.eng.pk, self.math.pk})
        live = {(c.group_id, int(c.amount)) for c in Charge.objects.filter(student=s, cancelled=False)}
        self.assertEqual(live, {(None, due(295_000)), (self.math.pk, due(295_000))})

    def test_remove_from_only_group_moves_to_waiting(self):
        from academics.waiting import waiting_qs
        self.add(self.eng)
        s = Student.objects.get()
        self.client.post(f'/ustoz/oquvchilar/{self.eng.pk}/{s.pk}/chiqarish/')
        s.refresh_from_db()
        self.assertFalse(s.has_left)                                  # 2026-12-10 dan: chiqqanlarga emas, kutayotganlarga
        self.assertIn(s, waiting_qs())
        self.assertFalse(Charge.objects.filter(student=s, cancelled=False).exists())
        self.assertNotIn(s.pk, member_ids(self.eng))

    def test_remove_primary_keeps_other_group(self):
        self.add(self.eng)
        self.add(self.ielts)
        s = Student.objects.get()
        self.client.post(f'/ustoz/oquvchilar/{self.eng.pk}/{s.pk}/chiqarish/')
        s.refresh_from_db()
        self.assertFalse(s.has_left)
        self.assertEqual(s.group, self.ielts)
        self.assertEqual(student_group_ids(s), {self.ielts.pk})
        live = [(c.group_id, int(c.amount)) for c in Charge.objects.filter(student=s, cancelled=False)]
        self.assertEqual(live, [(None, due(495_000))])

    def test_other_teachers_group_forbidden(self):
        self.assertEqual(self.client.get(f'/ustoz/oquvchilar/{self.math.pk}/').status_code, 404)
        self.assertEqual(self.add(self.math).status_code, 404)

    def test_school_groups_not_included(self):
        school = Branch.objects.create(organization=Organization.objects.create(name='Asosiy maktab'), name='Asosiy')
        g = Group.objects.create(name='5-A', branch=school)
        Teaching.objects.create(teacher=self.teacher, subject=Subject.objects.get(name='Ingliz tili'), group=g)
        self.assertEqual(self.client.get(f'/ustoz/oquvchilar/{g.pk}/').status_code, 404)

    def test_teacher_home_button(self):
        self.assertContains(self.client.get('/ustoz/'), '/ustoz/oquvchilar/')

    @override_settings(TEACHER_ROSTER_UNTIL=(timezone.localdate() - timedelta(days=1)).isoformat())
    def test_closed_after_deadline(self):
        self.assertEqual(self.client.get('/ustoz/oquvchilar/').status_code, 404)
        self.assertEqual(self.add(self.eng).status_code, 404)
        self.assertNotContains(self.client.get('/ustoz/'), '/ustoz/oquvchilar/')
