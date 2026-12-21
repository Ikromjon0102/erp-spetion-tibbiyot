from django.db import migrations

PERM = 'payments.cashbox'


def add_perm(apps, schema_editor):
    """Kassa qoldig'i va ko'chirish (21.12): to'lov qabul qiladigan (`payments.accept`) va hisobchi lavozimlari namunasiga
    hamda shunday xodimlarga. Maktab egasi — hammasi o'zi bor."""
    Position = apps.get_model('panel', 'Position')
    StaffProfile = apps.get_model('panel', 'StaffProfile')
    for pos in Position.objects.all():
        if PERM not in pos.default_perms and ('payments.accept' in pos.default_perms or pos.name == 'Hisobchi'):
            pos.default_perms = list(pos.default_perms) + [PERM]
            pos.save(update_fields=['default_perms'])
    for sp in StaffProfile.objects.select_related('position'):
        if PERM not in sp.perms and ('payments.accept' in sp.perms or sp.position.name == 'Hisobchi'):
            sp.perms = list(sp.perms) + [PERM]
            sp.save(update_fields=['perms'])


class Migration(migrations.Migration):
    dependencies = [('panel', '0015_charges_permission_center')]
    operations = [migrations.RunPython(add_perm, migrations.RunPython.noop)]
