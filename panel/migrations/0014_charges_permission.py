from django.db import migrations

PERM = 'payments.charges'
POSITIONS = ('Maktab egasi', 'Direktor', 'Filial rahbari')


def add_perm(apps, schema_editor):
    """Oylik hisobni bekor qilish/tiklash (19.12, founder): rahbariyat va filial rahbarlari — lavozim namunasi va mavjud xodimlar."""
    Position = apps.get_model('panel', 'Position')
    StaffProfile = apps.get_model('panel', 'StaffProfile')
    for pos in Position.objects.filter(name__in=POSITIONS):
        if PERM not in pos.default_perms:
            pos.default_perms = list(pos.default_perms) + [PERM]
            pos.save(update_fields=['default_perms'])
        for sp in StaffProfile.objects.filter(position=pos):
            if PERM not in sp.perms:
                sp.perms = list(sp.perms) + [PERM]
                sp.save(update_fields=['perms'])


class Migration(migrations.Migration):
    dependencies = [('panel', '0013_exams_permissions')]
    operations = [migrations.RunPython(add_perm, migrations.RunPython.noop)]
