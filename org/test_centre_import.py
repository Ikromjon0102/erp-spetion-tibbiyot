"""O'quv markaz ma'lumotlarini kiritish (org/centre_import.py)."""
import os
import unittest
from pathlib import Path

from django.conf import settings
from django.test import TestCase, override_settings

from accounts.models import Student, User
from academics.enrollment import student_group_ids
from academics.models import Group, Teaching
from org.models import Branch, Organization

from .centre_import import group_name, person, phones_in

DATA = Path(settings.BASE_DIR) / 'datalar' / "o'quv markaz"


class HelperTests(TestCase):
    def test_person(self):
        self.assertEqual(person('Madina Kamoldinova'), ('Kamoldinova', 'Madina'))
        self.assertEqual(person('Abdumajidov Muxammadiyor ( out )'), ('Abdumajidov', 'Muxammadiyor'))
        self.assertEqual(person('Azamjanov Oktamjon +998774073738'), ('Azamjanov', 'Oktamjon'))
        self.assertEqual(person('Baxriddinov Sanjar®️'), ('Baxriddinov', 'Sanjar'))
        self.assertEqual(person('Botiraliyev jaxongir'), ('Botiraliyev', 'Jaxongir'))

    def test_phones(self):
        self.assertEqual(phones_in(941764213.0)[0], ['998941764213'])
        self.assertEqual(phones_in('94-306-23-24')[0], ['998943062324'])
        self.assertEqual(phones_in('(+)998508756167')[0], ['998508756167'])
        self.assertEqual(phones_in('9989958610030'), ([], ['9989958610030']))

    def test_group_name(self):
        self.assertEqual(group_name('Tueday 2-4 (CEFR)', 'Abdullayev Biloldinxoja'), 'CEFR 2-4 T (Biloldinxoja)')
        self.assertEqual(group_name('Monday Intermediate 4-6', None), 'Intermediate 4-6 M')
        self.assertEqual(group_name('Elementary (3-5) M', 'Abduxalil Abdujabborov'), 'Elementary 3-5 M (Abduxalil)')
        self.assertEqual(group_name('Guruh Dushanba, chorshanba, juma | 13:00-15:00', None), 'Guruh M 13-15')


@unittest.skipUnless(DATA.exists(), "datalar/o'quv markaz yo'q (faqat lokal)")
@override_settings(PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])
class RealFilesTests(TestCase):
    def test_import_real_folder(self):
        from .centre_import import apply
        org = Organization.objects.create(name="O'quv markaz", kind='center')
        for name in ('Markaz', 'Junior', 'IELTS zone', "Qo'g'ay"):
            Branch.objects.create(organization=org, name=name)
        dry = apply(DATA, commit=False)
        self.assertFalse(Student.objects.exists())                       # sinov — hech narsa yozilmadi
        report = apply(DATA, commit=True)
        self.assertEqual(dry['students_new'], report['students_new'])
        self.assertGreater(report['students_new'], 1000)
        self.assertGreater(report['students_enrolled'], 30)               # bir bola — bir nechta guruh
        self.assertEqual(report['teacher_not_found'], [])
        samandar = User.objects.get(phone_digits='998946741079')
        self.assertEqual(samandar.role, 'teacher')
        self.assertEqual(set(samandar.branches.values_list('name', flat=True)), {'IELTS zone', "Qo'g'ay"})
        self.assertTrue(Teaching.objects.filter(teacher=samandar, group__name='IELTS 3-5 M (Samandar)').exists())
        self.assertEqual(Group.objects.get(name='IELTS 3-5 M (Samandar)').monthly_price, 495_000)
        multi = [s for s in Student.objects.all()[:2000] if len(student_group_ids(s)) > 1]
        self.assertTrue(multi)
        if os.environ.get('CENTRE_REPORT'):
            for k, v in report.items():
                print(k, v if not isinstance(v, list) else len(v))
            for k in ('teacher_not_found', 'no_teacher', 'price_pending', 'staff_new', 'staff_branch_added', 'bad_phone'):
                print('---', k)
                for line in report.get(k, []):
                    print('   ', line)
