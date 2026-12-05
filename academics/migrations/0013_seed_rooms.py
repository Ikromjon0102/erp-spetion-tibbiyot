"""Mavjud guruh/dars xonalaridan filial xonalari ro'yxatini tuzish; «8-xona» → «8» (ekranda baribir «8-xona» ko'rinadi)."""
from django.db import migrations


def forwards(apps, schema_editor):
    from academics.rooms import normalize
    Group = apps.get_model('academics', 'Group')
    Lesson = apps.get_model('academics', 'Lesson')
    Room = apps.get_model('academics', 'Room')
    seen = set()
    for g in Group.objects.exclude(room='').exclude(branch__isnull=True):
        name = normalize(g.room)
        if name != g.room:
            g.room = name
            g.save(update_fields=['room'])
        seen.add((g.branch_id, name))
    for les in Lesson.objects.exclude(room='').select_related('teaching__group'):
        name = normalize(les.room)
        if name != les.room:
            les.room = name
            les.save(update_fields=['room'])
        if les.teaching.group.branch_id:
            seen.add((les.teaching.group.branch_id, name))
    for branch_id, name in seen:
        if name:
            Room.objects.get_or_create(branch_id=branch_id, name=name)


class Migration(migrations.Migration):
    dependencies = [('academics', '0012_rooms')]
    operations = [migrations.RunPython(forwards, migrations.RunPython.noop)]
