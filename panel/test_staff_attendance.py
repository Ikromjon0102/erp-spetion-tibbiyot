from datetime import datetime, time, timedelta
from io import BytesIO

import openpyxl
from django.test import TestCase
from django.utils import timezone

from access.models import AccessEvent, Device
from accounts.models import User
from org.models import Branch, Organization

from .tests import FAST, make_staff


@FAST
class StaffAttendanceTests(TestCase):
    """Ustoz/xodim jurnali: birinchi kirish — keldi, kunning oxirgi skani chiqish bo'lsa — ketdi; boshqa filial skani kirmaydi."""

    def setUp(self):
        self.branch = Branch.objects.create(organization=Organization.objects.create(name='Asosiy maktab'), name='Asosiy')
        other = Branch.objects.create(organization=Organization.objects.create(name='Tibbiyot'), name='Asosiy')
        self.director = make_staff('dir', 'Direktor')
        self.director.branches.set([self.branch])
        self.teacher = User.objects.create(username='t1', last_name='Ergashev', first_name='Ikromjon', role='teacher', access_id='7032')
        self.teacher.branches.set([self.branch])
        nophoto = User.objects.create(username='t2', last_name='Yuzsiz', first_name='Ustoz', role='teacher')
        nophoto.branches.set([self.branch])
        self.din = Device.objects.create(name='kirish1', direction='in', branch=self.branch)
        self.dout = Device.objects.create(name='chiqish1', direction='out', branch=self.branch)
        self.foreign = Device.objects.create(name='k', direction='in', branch=other)
        self.today = timezone.localdate()

    def scan(self, device, h, m, day=None):
        at = timezone.make_aware(datetime.combine(day or self.today, time(h, m)))
        AccessEvent.objects.create(device=device, employee_no='7032', direction=device.direction, occurred_at=at)

    def test_month_grid_today_and_excel(self):
        self.scan(self.foreign, 7, 0)                # boshqa filial terminali — hisobga olinmaydi
        self.scan(self.din, 8, 5)
        self.scan(self.dout, 12, 0)                  # tanaffus
        self.scan(self.din, 12, 30)
        self.scan(self.dout, 17, 10)
        self.client.login(username='dir', password='x')
        r = self.client.get('/panel/xodimlar-davomati/')
        self.assertEqual(r.status_code, 200)
        row = next(p for p in r.context['people'] if p['user'] == self.teacher)
        cell = next(x['c'] for x in row['cells'] if x['d']['today'])
        self.assertEqual((cell['in'].strftime('%H:%M'), cell['out'].strftime('%H:%M')), ('08:05', '17:10'))
        self.assertEqual(row['present'], 1)
        self.assertEqual(r.context['today_stats']['came'], 1)
        self.assertNotIn('Yuzsiz', r.content.decode())               # Face ID siz — ro'yxatda yo'q
        x = self.client.get('/panel/xodimlar-davomati/?export=xlsx')
        self.assertEqual(x.status_code, 200)
        ws = openpyxl.load_workbook(BytesIO(x.content)).active
        texts = [c.value for r_ in ws.iter_rows() for c in r_ if c.value]
        self.assertIn('Ergashev Ikromjon', texts)
        self.assertIn('08:05\n17:10', texts)

    def test_last_scan_in_means_out_unknown(self):
        self.scan(self.din, 8, 0)
        self.scan(self.dout, 13, 0)
        self.scan(self.din, 13, 20)                  # qaytib kirdi, chiqishda skan qilmadi
        self.client.login(username='dir', password='x')
        r = self.client.get('/panel/xodimlar-davomati/')
        row = next(p for p in r.context['people'] if p['user'] == self.teacher)
        cell = next(x['c'] for x in row['cells'] if x['d']['today'])
        self.assertIsNone(cell['out'])

    def test_requires_staff_view(self):
        make_staff('kassa', 'Direktor', perms=['payments.view'])
        self.client.login(username='kassa', password='x')
        self.assertNotEqual(self.client.get('/panel/xodimlar-davomati/').status_code, 200)


class PanelPresenceStateTests(TestCase):
    """Panel (xodimlar) uchun: tanaffusda «Tashqarida», chiqish vaqti o'tib qaytmagan — «Erta chiqqan?», keyin — «Ketdi»."""

    def test_states(self):
        from unittest import mock
        from .views_students import _presence_state
        today = timezone.localdate()
        at = lambda h, m: timezone.make_aware(datetime.combine(today, time(h, m)))
        p = {'in': at(8, 0), 'out': at(11, 30)}
        with mock.patch('access.models.leave_from', return_value=time(16, 0)), \
                mock.patch('panel.views_students.is_break_time', return_value=True):
            self.assertEqual(_presence_state(p, today, 'Kelmagan')[1], 'Tashqarida · 11:30')
        with mock.patch('access.models.leave_from', return_value=time(16, 0)), \
                mock.patch('panel.views_students.is_break_time', return_value=False):
            self.assertEqual(_presence_state(p, today, 'Kelmagan')[1], 'Erta chiqqan? · 11:30')
            self.assertEqual(_presence_state({'in': at(8, 0), 'out': at(16, 20)}, today, 'Kelmagan')[1], 'Ketdi')
