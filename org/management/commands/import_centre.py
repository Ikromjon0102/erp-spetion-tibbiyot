"""O'quv markaz ma'lumotlarini kiritish: python manage.py import_centre "datalar/o'quv markaz" [--commit]"""
from django.core.management.base import BaseCommand

from org.centre_import import apply

COUNTS = ('teachers_new', 'groups_new', 'students_new', 'students_enrolled', 'students_dup', 'parents_new')
LISTS = ('staff_new', 'staff_branch_added', 'parent_to_staff', 'teacher_not_found', 'no_teacher', 'price_pending',
         'left_skipped', 'bad_phone', 'no_phone', 'notes')


class Command(BaseCommand):
    help = "O'quv markaz: xodimlar, guruhlar, o'quvchilar (datalar/o'quv markaz). --commit bo'lmasa — faqat sinov"

    def add_arguments(self, parser):
        parser.add_argument('root')
        parser.add_argument('--commit', action='store_true')

    def handle(self, root, commit, **opts):
        report = apply(root, commit=commit)
        w = self.stdout.write
        w('KIRITILDI' if commit else 'SINOV (bazaga yozilmadi)')
        for k in COUNTS:
            w(f'{k}: {report[k]}')
        for k in LISTS:
            v = report.get(k)
            if v:
                w(f'--- {k} ({len(v)})')
                for line in (v if isinstance(v, list) else [v]):
                    w(f'  {line}')
