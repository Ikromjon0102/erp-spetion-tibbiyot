"""O'quv markaz: bir o'quvchi bir nechta guruhda (Enrollment) — jurnal, jadval, hisob, panel."""
from datetime import date, time
from decimal import Decimal

from django.test import TestCase, override_settings
from django.utils import timezone

from accounts.child_data import child_context
from accounts.models import Student, User
from billing.models import BillingSettings, Charge
from billing.services import account, ensure_charges
from org.models import Branch, Organization
from panel.tests import make_staff

from .enrollment import member_ids, student_group_ids
from .models import Enrollment, Group, Lesson, Subject, Teaching

FAST = override_settings(PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])


@FAST
class EnrollmentTests(TestCase):
    def setUp(self):
        self.org = Organization.objects.create(name="O'quv markaz", kind='center')
        self.branch = Branch.objects.create(organization=self.org, name='Junior')
        cfg = BillingSettings.get(self.org)
        self.month = timezone.localdate().replace(day=1)
        cfg.monthly_price, cfg.billing_start = 295_000, self.month
        cfg.save()
        self.eng = Group.objects.create(name='Junior 1-3 M', branch=self.branch, monthly_price=295_000)
        self.math = Group.objects.create(name='Matematika 3-5 T', branch=self.branch, monthly_price=300_000)
        u = User.objects.create(username='s1', first_name='Ali', last_name='Valiyev', role='student')
        self.st = Student.objects.create(user=u, group=self.eng, branch=self.branch)
        self.parent = User.objects.create(username='p1', role='parent', phone_digits='998901112233')
        self.st.parents.add(self.parent)
        self.teacher = User.objects.create(username='t1', role='teacher', first_name='Ustoz')
        for g, subj, wd in ((self.eng, 'Ingliz tili', 0), (self.math, 'Matematika', 1)):
            t = Teaching.objects.create(teacher=self.teacher if g == self.math else None, subject=Subject.objects.create(name=subj), group=g)
            Lesson.objects.create(teaching=t, weekday=wd, period=1, start=time(13), end=time(15))
        Enrollment.objects.create(student=self.st, group=self.math, joined_on=self.month)

    def test_membership_schedule_and_permissions(self):
        self.assertEqual(student_group_ids(self.st), {self.eng.pk, self.math.pk})
        self.assertIn(self.st.pk, member_ids(self.math))
        ctx = child_context(self.st, self.parent)
        subjects = {l['subject'] for d in ctx['days'] for l in d['lessons']}
        self.assertEqual(subjects, {'Ingliz tili', 'Matematika'})                # ikkala guruh jadvali
        from accounts.permissions import can_view_student
        self.assertTrue(can_view_student(self.teacher, self.st))                 # faqat qo'shimcha guruhda dars beradi

    def test_charges_per_group(self):
        ensure_charges([self.st.pk], timezone.localdate())
        rows = {(c.group_id, int(c.amount)) for c in Charge.objects.filter(student=self.st, month=self.month)}
        self.assertEqual(rows, {(None, 295_000), (self.math.pk, 300_000)})
        self.assertEqual(account(self.st)['charged'], Decimal(595_000))
        ensure_charges([self.st.pk], timezone.localdate())                       # qayta — takrorlanmaydi
        self.assertEqual(Charge.objects.filter(student=self.st).count(), 2)

    def test_panel_add_and_leave(self):
        make_staff('rahbar', 'Direktor', perms=['students.view', 'students.change']).branches.set([self.branch])
        self.client.login(username='rahbar', password='x')
        other = Group.objects.create(name='Rus tili 1-3 T', branch=self.branch)
        r = self.client.post(f'/panel/oquvchilar/{self.st.pk}/guruh/qoshish/', {'group': other.pk})
        self.assertEqual(r.status_code, 302)
        self.assertIn(other.pk, student_group_ids(self.st))
        page = self.client.get(f'/panel/oquvchilar/{self.st.pk}/')
        self.assertContains(page, 'Rus tili 1-3 T')
        e = Enrollment.objects.get(student=self.st, group=self.math)
        self.client.post(f'/panel/oquvchilar/{self.st.pk}/guruh/{e.pk}/chiqarish/')
        e.refresh_from_db()
        self.assertIsNotNone(e.left_on)
        self.assertNotIn(self.math.pk, student_group_ids(self.st))
        self.assertNotIn(self.st.pk, member_ids(self.math))

    def test_payroll_share_split(self):
        from billing.models import Payment
        from finance.payroll import percent_base
        ensure_charges([self.st.pk], timezone.localdate())
        Payment.objects.create(student=self.st, amount=595_000, paid_on=timezone.localdate())
        total, count = percent_base(self.teacher, self.branch, self.month)
        self.assertEqual((round(total), count), (300_000, 1))                      # faqat matematika ulushi
