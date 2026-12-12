from django.db import migrations

EXAMS = ['exams.view', 'exams.approve']
POSITIONS = ('Maktab egasi', 'Direktor', "Zam (o'quv ishlari)")


def add_perms(apps, schema_editor):
    """Imtihon natijalari: tasdiqlash — zavuch va rahbariyatning kundalik ishi, lavozim namunalari va mavjud xodimlarga."""
    Position = apps.get_model('panel', 'Position')
    StaffProfile = apps.get_model('panel', 'StaffProfile')
    for pos in Position.objects.filter(name__in=POSITIONS):
        pos.default_perms = list(pos.default_perms) + [p for p in EXAMS if p not in pos.default_perms]
        pos.save(update_fields=['default_perms'])
        for sp in StaffProfile.objects.filter(position=pos):
            sp.perms = list(sp.perms) + [p for p in EXAMS if p not in sp.perms]
            sp.save(update_fields=['perms'])


class Migration(migrations.Migration):
    dependencies = [('panel', '0012_leadership_threads')]
    operations = [migrations.RunPython(add_perms, migrations.RunPython.noop)]
