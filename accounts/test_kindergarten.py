from datetime import time, timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from academics.models import Group, Lesson, Subject, Teaching
from accounts.models import Student, User
from meals import services
from meals.models import MealType
from org.models import Branch, Organization


class KindergartenChildPageTests(TestCase):
    """Bog'chada baho, imtihon va vazifa yo'q; jadval — mashg'ulotlar."""

    def setUp(self):
        parent = User.objects.create_user('998970', password='x', role='parent')
        self.kg_org = Organization.objects.create(name="Bog'cha T", short_name='BT', kind='kindergarten', brand_color='#F97316')
        self.school_org = Organization.objects.create(name='Maktab T', short_name='MT', kind='school', brand_color='#1E3A8A')
        self.kids = []
        for name, org in (('Bobur', self.kg_org), ('Aziz', self.school_org)):
            br = Branch.objects.create(organization=org, name='Asosiy')
            u = User.objects.create_user(f'k-{name}', password='x', role='student', first_name=name, last_name='T')
            s = Student.objects.create(user=u, group=Group.objects.create(name=f'g-{name}', branch=br))
            s.parents.add(parent)
            self.kids.append(s)
        self.client.force_login(parent)

    def page(self, student):
        return self.client.get(reverse('student_detail', args=[student.pk])).content.decode()

    def test_kindergarten_page_has_no_grades(self):
        body = self.page(self.kids[0])
        self.assertNotIn('data-tab="grades"', body)
        self.assertNotIn('id="tab-grades"', body)
        self.assertNotIn("O'rtacha baho", body)
        self.assertNotIn('data-tab="attendance"', body)
        self.assertNotIn('id="tab-attendance"', body)
        self.assertNotIn('kelmagan', body)                 # bog'chada terminal yo'q: skan bo'lmagani «kelmagan» emas

    def test_activities_appear_only_when_entered(self):
        kid = self.kids[0]
        self.assertNotIn('data-tab="schedule"', self.page(kid))
        t = Teaching.objects.create(group=kid.group, subject=Subject.objects.create(name='Ingliz tili T'))
        Lesson.objects.create(teaching=t, weekday=0, period=1, start=time(10), end=time(10, 20))
        body = self.page(kid)
        self.assertIn('data-tab="schedule"', body)
        self.assertIn("Mashg'ulot", body)

    def test_menu_tab_shows_days_from_today(self):
        kid, today = self.kids[0], timezone.localdate()
        self.assertNotIn('data-tab="menu"', self.page(kid))           # taomnoma moduli o'chiq
        self.kg_org.meals_enabled = True
        self.kg_org.save()
        self.assertIn('Menyu hali kiritilmagan', self.page(kid))
        plan = services.get_plan(self.kg_org)
        plan.cycle_length, plan.weekdays = 2, '0,1,2,3,4,5,6'
        plan.set_today(2)
        plan.save()
        lunch = MealType.objects.filter(organization=self.kg_org).first()
        services.set_entry(self.kg_org, 1, lunch, ['Mastava'])
        services.set_entry(self.kg_org, 2, lunch, ['Moshxo\'rda'])
        resp = self.client.get(reverse('student_detail', args=[kid.pk]))
        self.assertEqual([(d['date'], d['cycle_day']) for d in resp.context['menu_days']],
                         [(today, 2), (today + timedelta(days=1), 1)])
        body = resp.content.decode()
        self.assertIn('data-tab="menu"', body)
        self.assertIn('Bugungi menyu', body)
        self.assertNotIn('class="row meal-row"', body)                # ovqat jadvalga emas, «Menyu»ga chiqadi
        self.assertNotIn('data-tab="menu"', self.page(self.kids[1]))  # maktabda o'zgarish yo'q

    def test_school_page_keeps_grades(self):
        body = self.page(self.kids[1])
        self.assertIn('data-tab="grades"', body)
        self.assertIn('Jadval', body)

    def test_each_child_page_has_own_color(self):
        self.assertIn('--accent:#F97316', self.page(self.kids[0]))
        self.assertIn('--accent:#1E3A8A', self.page(self.kids[1]))

    def test_home_card_hides_average_for_kindergarten(self):
        body = self.client.get(reverse('home')).content.decode()
        self.assertEqual(body.count("O'rtacha baho"), 1)
