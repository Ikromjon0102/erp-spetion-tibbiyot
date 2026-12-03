from django.db import migrations
from django.utils import timezone

# Foydalanuvchi qarori (2026-12-03): chek kodlari. Hisoblagich hozirgi cheklar sonidan davom etadi.
CODES = {'Asosiy maktab': 'SPS', 'Tibbiyot maktabi': 'SMS', "O'quv markaz": 'SLS', "Bog'cha": 'SL'}


def forward(apps, schema_editor):
    Organization = apps.get_model('org', 'Organization')
    Payment = apps.get_model('billing', 'Payment')
    ReceiptCounter = apps.get_model('billing', 'ReceiptCounter')
    year = timezone.localdate().year
    for org in Organization.objects.all():
        code = CODES.get(org.name)
        if code and not org.receipt_prefix:
            org.receipt_prefix = code
            org.save(update_fields=['receipt_prefix'])
        n = Payment.objects.filter(student__branch__organization=org).count()
        ReceiptCounter.objects.get_or_create(organization=org, year=year, defaults={'last': n})


class Migration(migrations.Migration):
    dependencies = [
        ('billing', '0007_receiptcounter'),
        ('org', '0008_organization_receipt_prefix'),
    ]
    operations = [migrations.RunPython(forward, migrations.RunPython.noop)]
