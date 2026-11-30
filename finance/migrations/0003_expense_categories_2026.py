"""Xarajat kategoriyalari — founder ro'yxati (2026-11-30), hamma tashkilot uchun bir xil.

Oylik kategoriyalari (ustozlar avansi/oyligi, texnik xodimlar oyligi) — tizim kategoriyasi: «Oyliklar» bo'limida to'langanda
avtomatik yoziladi, xarajatlar sahifasidan qo'lda tanlanmaydi (ikki marta yozilmasin). Eski kategoriyalardagi xarajatlar
yangisiga o'tkaziladi, eskilari o'chiriladi."""
from django.db import migrations

CATEGORIES = [
    ("Oziq-ovqat mahsulotlari", False),
    ("Oshxona buyumlari (idish-tovoq, qozon, jihozlar)", False),
    ("Non va sut mahsulotlari", False),
    ("Ustozlarga avans", True),
    ("Ustozlarga oylik", True),
    ("Texnik xodimlar oyligi (oshpaz, farrosh, qorovul)", True),
    ("Ish haqi soliqlari va ijtimoiy to'lovlar", False),
    ("Mukofot va rag'batlantirish", False),
    ("Elektr energiyasi (svet)", False),
    ("Suv (kommunal)", False),
    ("Gaz / isitish", False),
    ("Maktabga ichimlik suvi", False),
    ("Internet va telefon aloqasi", False),
    ("Chiqindi olib ketish", False),
    ("Kanselyariya (qog'oz, ruchka, printer kartriji)", False),
    ("Darsliklar va o'quv qo'llanmalari", False),
    ("Sport moslamalari", False),
    ("Ko'rgazmali qurollar va o'quv jihozlari", False),
    ("Maishiy texnika", False),
    ("Mebel (parta, stul, shkaf)", False),
    ("Tozalash va gigiyena vositalari", False),
    ("Ta'mirlash va texnik xizmat", False),
    ("Xavfsizlik (kamera, o't o'chirgich)", False),
    ("Bino ijarasi", False),
    ("Reklama va marketing", False),
    ("Transport va yo'l xarajatlari", False),
    ("Bayram va tadbirlar", False),
    ("Bank xizmatlari va litsenziya to'lovlari", False),
    ("Asoschi xarajatlari", False),
    ("Ehtimoliy (kutilmagan) xarajatlar", False),
]

OLD_TO_NEW = {
    'Ijara': 'Bino ijarasi',
    'Kommunal (svet, gaz, suv)': 'Elektr energiyasi (svet)',
    'Oziq-ovqat (taomnoma uchun)': 'Oziq-ovqat mahsulotlari',
    "Jihoz va ta'mirlash": "Ta'mirlash va texnik xizmat",
    'Reklama': 'Reklama va marketing',
    "Soliq va to'lovlar": "Bank xizmatlari va litsenziya to'lovlari",
    'Transport': "Transport va yo'l xarajatlari",
    'Maosh': 'Ustozlarga oylik',
    'Boshqa': 'Ehtimoliy (kutilmagan) xarajatlar',
}


def forward(apps, schema_editor):
    Cat = apps.get_model('finance', 'ExpenseCategory')
    Expense = apps.get_model('finance', 'Expense')
    Recurring = apps.get_model('finance', 'RecurringExpense')
    new = {}
    for i, (name, system) in enumerate(CATEGORIES, 1):
        c, _ = Cat.objects.update_or_create(name=name, defaults={'order': i, 'is_system': system})
        new[name] = c
    for c in Cat.objects.exclude(pk__in=[c.pk for c in new.values()]):
        target = new.get(OLD_TO_NEW.get(c.name, 'Ehtimoliy (kutilmagan) xarajatlar'))
        Expense.objects.filter(category=c).update(category=target)
        Recurring.objects.filter(category=c).update(category=target)
        c.delete()


class Migration(migrations.Migration):
    dependencies = [('finance', '0002_seed_categories')]
    operations = [migrations.RunPython(forward, migrations.RunPython.noop)]
