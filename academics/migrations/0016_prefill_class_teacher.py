"""Sinf rahbari — maktab jadvalidagi «Kelajak darsi» (Кл. руководитель) ustozi (18.12; founder panelda tekshiradi/o'zgartiradi).
Faqat bitta ustoz bo'lsa yoziladi; allaqachon belgilangan bo'lsa tegilmaydi."""
from django.db import migrations


def prefill(apps, schema_editor):
    Group = apps.get_model('academics', 'Group')
    Teaching = apps.get_model('academics', 'Teaching')
    for g in Group.objects.filter(class_teacher__isnull=True, branch__organization__kind='school'):
        ids = set(Teaching.objects.filter(group=g, subject__name='Kelajak darsi', teacher__isnull=False).values_list('teacher_id', flat=True))
        if len(ids) == 1:
            g.class_teacher_id = ids.pop()
            g.save(update_fields=['class_teacher'])


class Migration(migrations.Migration):
    dependencies = [('academics', '0015_group_class_teacher')]
    operations = [migrations.RunPython(prefill, migrations.RunPython.noop)]
