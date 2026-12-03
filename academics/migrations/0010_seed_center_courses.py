"""O'quv markaz narxlar ro'yxati (founder/Sherzodbek, 2026-12-03). Faqat kind='center' tashkilotlarga; maktab va bog'chaga tegilmaydi.
Guruhlarga bosqich biriktirilmaydi — guruhlarning o'z narxi (hozir hammasida bor) ustun, hech kimning hisobi o'zgarmaydi."""
from django.db import migrations

COURSES = [
    ('Ingliz tili', [('Beginner', 295000), ('Elementary', 295000), ('Pre-Intermediate', 295000), ('Intermediate', 295000),
                     ('Upper-Intermediate', 345000), ('Advanced', 395000), ('IELTS Standard', 495000), ('IELTS Max', 545000)]),
    ('CEFR', [('CEFR', 495000)]),
    ('Junior', [('Junior', 295000)]),
    ('Matematika', [('Matematika', 295000)]),
    ('SAT', [('SAT', 295000)]),
    ('Ona tili', [('Ona tili', 295000)]),
    ('Rus tili', [('Rus tili', 295000)]),
]


def seed(apps, schema_editor):
    Organization = apps.get_model('org', 'Organization')
    Course = apps.get_model('academics', 'Course')
    Level = apps.get_model('academics', 'Level')
    for org in Organization.objects.filter(kind='center'):
        for ci, (cname, levels) in enumerate(COURSES, 1):
            course, _ = Course.objects.get_or_create(organization=org, name=cname, defaults={'order': ci})
            for li, (lname, price) in enumerate(levels, 1):
                Level.objects.get_or_create(course=course, name=lname, defaults={'order': li, 'monthly_price': price, 'duration_months': 3})


class Migration(migrations.Migration):
    dependencies = [('academics', '0009_course_levels'), ('org', '0009_organization_receipt_slogan')]
    operations = [migrations.RunPython(seed, migrations.RunPython.noop)]
