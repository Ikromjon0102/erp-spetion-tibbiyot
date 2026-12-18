"""Eskiz kabinetidagi tasdiqlangan matnlar (18.12.2026 holati, ID lar Eskiz'dagi). «SPETION SCHOOL» — hali moderatsiyada, faolsiz."""
from django.db import migrations

TEMPLATES = [
    ("Qarz: muddati o'tdi (Eskiz 91895)", True,
     "Assalomu aleykum! Farzandingizni oylik tolovlari kuni muddatidan o'tib ketganligini ogohlantiramiz va to'lovni vaqtidan "
     "kechiktirmasligingizni so'raymiz, aks xolda farzandingizni darsga qo'ya olmaymiz. Tushunganingiz uchun rahmat!"),
    ("To'lov kuni keldi (Eskiz 91894)", True,
     "Assalomu aleykum! Farzandingizni oylik tolovlari kuni kelganini ogohlantiramiz va to'lovni vaqtidan kechiktirmasligingizni "
     "so'raymiz. Hamkorlik uchun tashakkur"),
    ("To'lov kuni yaqinlashmoqda (Eskiz 91893)", True,
     "Assalomu aleykum! Farzandingizni oylik tolovlari yaqinlashayotganini ogohlantiramiz va to'lovni vaqtidan kechiktirmasligingizni "
     "so'raymiz. Hamkorlik uchun tashakkur!"),
    ("Qarz: SPETION SCHOOL (moderatsiyada)", False,
     "Assalomu aleykum! Farzandingizni SPETION SCHOOL dagi oylik tolovlari kuni muddatidan o'tib ketganligini ogohlantiramiz va "
     "to'lovni vaqtidan kechiktirmasligingizni so'raymiz, aks xolda farzandingizni maktab xududiga qo'ya olmaymiz. Tushunganingiz uchun rahmat!"),
]


def seed(apps, schema_editor):
    T = apps.get_model('sms', 'SmsTemplate')
    for name, active, text in TEMPLATES:
        T.objects.get_or_create(name=name, defaults={'text': text, 'is_active': active, 'kind': 'debt'})


class Migration(migrations.Migration):
    dependencies = [('sms', '0001_initial')]
    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]
