"""wipe_branch_copy: faqat filialga tegishli narsalar o'chadi, umumiy hisoblar (ustoz, ota-ona) qoladi."""
import io
import json
import tempfile
from datetime import date, time
from pathlib import Path

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import TestCase
from django.utils import timezone

from academics.models import Group, Lesson, Subject, Teaching
from access.models import AccessEvent, Device
from accounts.models import Student, User
from billing.models import Charge, Payment
from journal.models import Attendance
from notices.models import Announcement
from org.models import Branch, Organization
from tgbot.models import TelegramLink


class WipeBranchCopyTests(TestCase):
    def setUp(self):
        self.tib = Branch.objects.create(organization=Organization.objects.create(name='Tibbiyot'), name='Asosiy')
        self.centre = Branch.objects.create(organization=Organization.objects.create(name='Markaz', kind='center'), name='Markaz')
        self.g = Group.objects.create(name='7-Sinf', year='2026', branch=self.tib)
        self.cg = Group.objects.create(name='IELTS', year='2026', branch=self.centre)
        subj = Subject.objects.create(name='Kimyo')
        # ikki tashkilotda ishlaydigan ustoz (telefonli) — qolishi kerak
        self.teacher = User.objects.create_user(username='t', password='x', role='teacher', phone='+998901112233')
        self.teacher.branches.add(self.tib, self.centre)
        TelegramLink.objects.create(user=self.teacher, chat_id=111)
        t = Teaching.objects.create(teacher=self.teacher, subject=subj, group=self.g)
        Teaching.objects.create(teacher=self.teacher, subject=subj, group=self.cg)
        lesson = Lesson.objects.create(teaching=t, weekday=0, period=1, start=time(8, 30), end=time(9, 15))
        # o'quvchi + hisob, to'lov, davomat
        self.kid = Student.objects.create(user=User.objects.create_user(username='k', password='x', role='student'), group=self.g, branch=self.tib)
        Charge.objects.create(student=self.kid, month=date(2026, 11, 1), base_price=1, amount=1)
        Payment.objects.create(student=self.kid, amount=1)
        Attendance.objects.create(student=self.kid, lesson=lesson, date=date(2026, 11, 30), status='present')
        # ota-onalar: telefonli (qoladi), telefonsiz faqat Tibbiyot (o'chadi), telefonsiz lekin markazda ham farzandi (qoladi)
        self.parent = User.objects.create_user(username='p', password='x', role='parent', phone='+998907778899')
        self.lone = User.objects.create_user(username='lone', password='x', role='parent')
        self.both = User.objects.create_user(username='both', password='x', role='parent')
        self.kid.parents.add(self.parent, self.lone, self.both)
        ck = Student.objects.create(user=User.objects.create_user(username='ck', password='x', role='student'), group=self.cg, branch=self.centre)
        ck.parents.add(self.both)
        self.centre_kid = ck
        dev = Device.objects.create(name='Kirish-1', token='tok1', branch=self.tib)
        AccessEvent.objects.create(device=dev, employee_no='20001', occurred_at=timezone.now(), student=self.kid)
        Announcement.objects.create(title='E', body='b', branch=self.tib)

    def run_cmd(self, *args):
        out = io.StringIO()
        call_command('wipe_branch_copy', '--branch', str(self.tib.pk), *args, stdout=out)
        return out.getvalue()

    def test_dry_run_changes_nothing(self):
        self.assertIn('SINOV', self.run_cmd())
        self.assertTrue(Student.objects.filter(pk=self.kid.pk).exists())
        self.assertEqual(Group.objects.filter(branch=self.tib).count(), 1)

    def test_commit_removes_branch_data_keeps_shared_accounts(self):
        out = self.run_cmd('--commit')
        self.assertIn("O'CHIRILDI", out)
        self.assertFalse(Student.objects.filter(branch=self.tib).exists())
        self.assertFalse(User.objects.filter(username='k').exists())
        self.assertFalse(Group.objects.filter(branch=self.tib).exists())
        self.assertFalse(Charge.objects.exists() or Payment.objects.exists() or Attendance.objects.exists())
        self.assertFalse(AccessEvent.objects.exists() or Announcement.objects.exists())
        self.assertTrue(Device.objects.filter(token='tok1').exists())                          # terminal qoladi
        self.assertFalse(User.objects.filter(username='lone').exists())                        # telefonsiz, faqat Tibbiyot
        for name in ('t', 'p', 'both', 'ck'):
            self.assertTrue(User.objects.filter(username=name).exists(), name)
        self.assertTrue(TelegramLink.objects.filter(user=self.teacher).exists())
        self.assertEqual(Teaching.objects.filter(teacher=self.teacher).count(), 1)               # markazdagi darsi qoldi
        self.assertEqual(list(self.centre_kid.parents.values_list('username', flat=True)), ['both'])

    def test_map_limits_phoneless_to_imported(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / 'map.json'
            p.write_text(json.dumps({'user': {'1': self.parent.pk}}), encoding='utf-8')     # «lone» importda yo'q
            self.run_cmd('--commit', '--map', str(p))
        self.assertTrue(User.objects.filter(username='lone').exists())

    def test_unknown_branch(self):
        with self.assertRaises(CommandError):
            call_command('wipe_branch_copy', '--branch', '999', stdout=io.StringIO())
