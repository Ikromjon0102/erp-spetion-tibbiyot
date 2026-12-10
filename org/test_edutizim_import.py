"""Markaz filiali: edutizim.uz eksportidan yangilash (org/markaz_import.py: parse_edutizim, match_groups). Ism va telefonlar — to'qima."""
import datetime
import json
import tempfile
from pathlib import Path

from django.test import TestCase, override_settings

from academics.models import Course, Group, Level, Teaching
from accounts.models import Student, User
from billing.models import BillingSettings
from org import markaz_import as mi
from org.models import Branch, Organization

DEC = mi.START


def kid(last, first, group, phone=None):
    u = User.objects.create_user(username=f'{last}-{first}'.lower(), role='student', first_name=first, last_name=last)
    User.objects.filter(pk=u.pk).update(date_joined=datetime.datetime(2026, 12, 1, tzinfo=datetime.timezone.utc))   # namunadan oldin
    s = Student.objects.create(user=u, group=group, branch=group.branch, joined_on=DEC)
    if phone:
        p = User.objects.create_user(username=phone, role='parent',
                                     phone=f'+{phone[:3]} {phone[3:5]} {phone[5:8]}-{phone[8:10]}-{phone[10:]}')
        s.parents.add(p)
    return s


def edu_student(sid, first, last, phone='', price=24583, joined='2026-10-09T10:00:00.000Z', q='active'):
    # edutizim'da familiya ko'pincha «firstName» maydonida
    return {'q': q, 'studentId': sid, 'firstName': first, 'lastName': last, 'phoneNumber': phone, 'price': price, 'joinedAt': joined}


class PairSimilarTests(TestCase):
    def test_spelling_variants_match_siblings_do_not(self):
        self.assertGreaterEqual(mi.pair_similar('Hashimova', 'Xurshida', 'Xoshimova', 'Xurshida'), 0.8)
        self.assertGreaterEqual(mi.pair_similar('Abdulhayev', 'Muhammad Yusuf', 'Abdulxayev', 'Muxammadyusuf'), 0.8)
        self.assertGreaterEqual(mi.pair_similar('Xurshida', 'Xoshimova', 'Hashimova', 'Xurshida'), 0.8)        # joyi almashgan
        self.assertLess(mi.pair_similar('Xabibullayeva', 'Mubina', 'Xabibullayeva', 'Muslima'), 0.8)            # opa-singil
        self.assertLess(mi.pair_similar('Maxmudjanova', 'Mubina', 'Axmadjanova', 'Mubina'), 0.8)
        self.assertLess(mi.pair_similar('Odiljanov', 'Ozodbek', 'Qodirjanov', 'Ozodbek'), 0.8)


@override_settings(PASSWORD_HASHERS=['django.contrib.auth.hashers.MD5PasswordHasher'])
class EdutizimImportTests(TestCase):
    def setUp(self):
        self.org = Organization.objects.create(name='Sinov markaz', kind='center')
        BillingSettings.objects.update_or_create(organization=self.org, defaults={'monthly_price': 295_000, 'billing_start': DEC})
        self.M = Branch.objects.create(organization=self.org, name='Markaz')
        Level.objects.create(course=Course.objects.create(organization=self.org, name='Matematika'), name='Matematika', monthly_price=295_000)
        self.jalol = User.objects.create_user('998900000010', role='teacher', first_name='Jaloliddin', last_name="Toshpo'latov",
                                              phone='+998 90 000-00-10')
        self.ranoxon = User.objects.create_user('998900000011', role='teacher', first_name="Ra'no", last_name='Madaminova',
                                                phone='+998 90 000-00-11')      # edutizim'da boshqa raqam — ism bo'yicha
        self.old = Group.objects.create(branch=self.M, name='Guruh M 15-17')
        self.a = kid('Hashimova', 'Xurshida', self.old)
        self.b = kid('Aliyev', 'Jasur', self.old, '998911111111')
        self.c = kid('Karimova', 'Laylo', self.old)
        self.gone = kid('Ketgan', 'Bola', self.old)                      # edutizim'da yo'q — chiqqanlarga
        raw = {
            'teachers': [{'_id': 't1', 'firstName': 'Jaloliddin', 'lastName': 'Toshpolatov', 'phoneNumber': '+998900000010'},
                         {'_id': 't2', 'firstName': 'Ranoxon', 'lastName': 'Madaminova', 'phoneNumber': '+998977777777'}],
            'groups': [
                {'_id': 'g1', 'name': 'Matematika MM 3-5 M', 'teacher': {'_id': 't1'}, 'course': {'name': 'Matematika M'},
                 'courseDay': {'days': [2, 4, 6]}, 'courseShift': {'startHour': '15:00', 'endHour': '17:00'}, 'room': {'name': '4-room asosiy'},
                 'startsAt': '2026-10-01T00:00:00.000Z', 'endsAt': '2026-12-30T00:00:00.000Z'},
                {'_id': 'g2', 'name': 'Biologiya  1-3 T  Katta', 'teacher': {'_id': 't2'}, 'course': {'name': 'Biologiya'},
                 'courseDay': {'days': [3, 5, 7]}, 'courseShift': {'startHour': '13:00', 'endHour': '15:00'}, 'room': {'name': 'Offmart  10'}},
            ],
            'groupStudents': {
                'g1': [edu_student('s6', 'Ikki', 'Fanli', '+998944444444', joined='2026-10-02T09:00:00.000Z'),
                       edu_student('s1', 'Xoshimova', 'Xurshida'), edu_student('s2', 'Jasur', 'Aliyev', '+998911111111'),
                       edu_student('s3', 'Karimova', 'Laylo 01.10'), edu_student('s9', 'Eski', 'Bola', q='left')],
                'g2': [edu_student('s2', 'Jasur', 'Aliyev', '+998911111111'),
                       edu_student('s6', 'Ikki', 'Fanli', '+998944444444', joined='2026-11-02T09:00:00.000Z'),
                       edu_student('s4', 'Yangi', 'Qiz', '+998922222222', joined='2026-12-07T09:00:00.000Z')],
            },
            'active': [], 'archive': [], 'teachers_extra': [],
            'newStudents': [{'_id': 's5', 'firstName': 'Kutayotgan', 'lastName': 'Bola', 'phoneNumber': '+998933333333'}],
        }
        self.path = Path(tempfile.mkdtemp()) / 'edu.json'
        self.path.write_text(json.dumps(raw), encoding='utf-8')

    def test_parse(self):
        d = mi.parse_edutizim(self.path)
        g1, g2 = d['groups']
        self.assertEqual((g1['name'], g1['days'], g1['start'], g1['minutes'], g1['price']), ('Matematika MM 3-5 M (Jaloliddin)', '024', '15:00', 120, 295_000))
        self.assertEqual((g2['name'], g2['days']), ('Biologiya 1-3 T Katta (Ranoxon)', '135'))
        jasur = next(s for s in d['students'] if s['first'] == 'Jasur')
        self.assertEqual((jasur['last'], {jasur['group']} | set(jasur['extra'])), ('Aliyev', {g1['name'], g2['name']}))
        self.assertEqual(len(d['students']), 5)                                  # chiqqan (left) — yo'q
        self.assertEqual(len(d['waiting']), 1)

    def test_commit(self):
        rep = mi.apply([mi.parse_edutizim(self.path)], commit=True)
        self.old.refresh_from_db()
        self.assertEqual(self.old.name, 'Matematika MM 3-5 M (Jaloliddin)')     # o'quvchilari bo'yicha topildi, nomi yangilandi
        self.assertEqual((self.old.weekdays, f'{self.old.start_time:%H:%M}'), ('024', '15:00'))
        self.a.refresh_from_db()
        self.assertEqual((self.a.user.last_name, self.a.group_id), ('Hashimova', self.old.pk))   # takror ochilmadi, yozilishi qoldi
        self.assertEqual(Student.objects.filter(user__first_name='Xurshida').count(), 1)
        bio = Group.objects.get(name='Biologiya 1-3 T Katta (Ranoxon)')
        self.assertEqual(bio.level, Level.objects.get(course__name='Biologiya'))
        self.assertEqual(int(bio.level.monthly_price), 295_000)
        self.assertTrue(Teaching.objects.filter(group=bio, teacher=self.ranoxon).exists())       # ism bo'yicha
        self.b.refresh_from_db()
        self.assertEqual(self.b.group_id, self.old.pk)                                             # asosiy guruhi o'zgarmadi
        self.assertTrue(self.b.enrollments.filter(group=bio, left_on__isnull=True).exists())       # ikkinchi guruh
        new = Student.objects.get(user__last_name='Yangi')
        self.assertEqual((new.group_id, str(new.joined_on)), (bio.pk, '2026-12-07'))
        two = Student.objects.get(user__last_name='Ikki')                                        # yangi, ikki fanda
        e = two.enrollments.get(left_on__isnull=True)
        self.assertEqual(str(e.joined_on), '2026-12-01')                                          # bugun emas — 01.12 dan
        extra = two.charges.get(month=DEC, group=e.group)
        self.assertEqual(extra.days, extra.month_days)                                           # dekabr to'liq
        self.gone.refresh_from_db()
        self.assertTrue(self.gone.has_left)
        self.assertFalse(Student.objects.filter(user__last_name='Kutayotgan').exists())           # guruhsizlar — alohida
        self.assertEqual(rep['counts']['match_fuzzy'], 1)

    def test_add_waiting(self):
        from academics.waiting import waiting_qs
        data = mi.parse_edutizim(self.path)
        rep = mi.add_waiting(data, commit=False)
        self.assertEqual(len(rep['added']), 1)
        self.assertFalse(Student.objects.filter(user__last_name='Kutayotgan').exists())          # sinov — yozilmadi
        mi.add_waiting(data, commit=True)
        s = Student.objects.get(user__last_name='Kutayotgan')
        self.assertIsNone(s.group_id)
        self.assertIn(s, waiting_qs())
        self.assertFalse(s.charges.filter(cancelled=False).exists())                              # joylanguncha hisob yo'q
        self.assertEqual(s.parents.first().phone_digits, '998933333333')
        again = mi.add_waiting(data, commit=True)                                                  # ikkinchi marta — takror ochilmaydi
        self.assertEqual((len(again.get('added', [])), len(again['exists'])), (0, 1))

    def test_stage_dates(self):
        from academics import stages
        mi.apply([mi.parse_edutizim(self.path)], commit=True)
        data = mi.parse_edutizim(self.path)
        rep = mi.set_stage_dates(data, commit=False)
        self.old.refresh_from_db()
        self.assertIsNone(self.old.stage_started_on)                                  # sinov — yozilmadi
        rep = mi.set_stage_dates(data, commit=True)
        self.assertEqual(len(rep['set']), 1)
        self.assertEqual(rep['no_dates'], ['Biologiya 1-3 T Katta (Ranoxon)'])
        self.old.refresh_from_db()
        self.assertEqual((self.old.stage_started_on, self.old.stage_months), (datetime.date(2026, 10, 1), 3))
        self.assertEqual(stages.ends_on(self.old), datetime.date(2026, 12, 31))
        again = mi.set_stage_dates(data, commit=True)                                  # qo'lda kiritilgan/bor sanaga tegilmaydi
        self.assertEqual((len(again.get('set', [])), len(again['kept'])), (0, 1))

    def test_months_between(self):
        d = datetime.date
        self.assertEqual(mi.stage_months_between(d(2026, 10, 1), d(2026, 12, 30)), 3)
        self.assertEqual(mi.stage_months_between(d(2026, 11, 1), d(2027, 1, 30)), 3)
        self.assertEqual(mi.stage_months_between(d(2026, 10, 1), d(2026, 11, 30)), 2)
        self.assertEqual(mi.stage_months_between(d(2025, 10, 1), d(2026, 12, 30)), 15)

    def test_stage_dates_wrong_year(self):
        raw = json.loads(self.path.read_text(encoding='utf-8'))
        raw['groups'][0]['startsAt'] = '2025-10-01T00:00:00.000Z'                      # edutizim'da yili xato
        self.path.write_text(json.dumps(raw), encoding='utf-8')
        mi.apply([mi.parse_edutizim(self.path)], commit=True)
        rep = mi.set_stage_dates(mi.parse_edutizim(self.path), commit=True)
        self.assertEqual(len(rep['check']), 1)
        self.old.refresh_from_db()
        self.assertEqual((self.old.stage_started_on, self.old.stage_months), (datetime.date(2026, 10, 1), 3))
