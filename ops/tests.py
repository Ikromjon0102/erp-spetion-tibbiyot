"""Tizim holati: faqat texnik admin ko'radi, surat yig'iladi va 30 kundan keyin o'chadi, bo'limlar rangi to'g'ri."""
import tempfile
from datetime import timedelta
from pathlib import Path

from django.core.cache import cache
from django.core.management import call_command
from django.test import TestCase, override_settings
from django.utils import timezone

from access.models import Device
from accounts.models import User
from org.models import Branch, Organization

from . import status
from .collect import _systemd_time, cpu_percent
from .models import HealthSample

TMP = tempfile.mkdtemp()
OFFLINE = dict(OPS_SSL_HOSTS=[], BOT_TOKEN='', OPS_SERVICES=[], OPS_BACKUP_DIR=TMP, OPS_HEALTH_LOG=str(Path(TMP) / 'log'))


@override_settings(**OFFLINE)
class SystemStatusTests(TestCase):
    def setUp(self):
        cache.clear()
        self.admin = User.objects.create_superuser('tech', password='x')

    def test_only_superuser_sees_page(self):
        url = '/panel/tizim/'
        self.assertEqual(self.client.get(url).status_code, 302)               # kirmagan — login sahifasi
        owner = User.objects.create_user('boss', password='x', role='admin')
        self.client.force_login(owner)
        self.assertEqual(self.client.get(url).status_code, 404)               # boshqalar uchun sahifa yo'qdek
        self.client.force_login(self.admin)
        r = self.client.get(url)
        self.assertEqual(r.status_code, 200)
        self.assertContains(r, 'Server yuklamasi')
        self.assertContains(r, 'Tizim holati')

    def test_collect_creates_sample_and_prunes_old(self):
        old = HealthSample.objects.create(at=timezone.now() - timedelta(days=31), data={})
        call_command('collect_health')
        call_command('collect_health')
        self.assertFalse(HealthSample.objects.filter(pk=old.pk).exists())
        self.assertEqual(HealthSample.objects.count(), 2)
        self.assertIn('disk', HealthSample.objects.first().data)

    def test_cpu_percent_from_counters(self):
        self.assertEqual(cpu_percent({'total': 1000, 'idle': 800}, {'total': 2000, 'idle': 1550}), 25.0)
        self.assertIsNone(cpu_percent(None, {'total': 1, 'idle': 1}))

    def test_systemd_time_is_utc(self):
        self.assertEqual(_systemd_time('@1764697508'), '2025-12-02T17:45:08+00:00')
        self.assertEqual(_systemd_time('Wed 2026-12-02 17:45:08 UTC'), '2026-12-02T17:45:08+00:00')
        self.assertIsNone(_systemd_time('n/a'))

    def test_server_levels_and_stale_sample(self):
        now = timezone.now()
        s = HealthSample.objects.create(at=now - timedelta(minutes=40), data={
            'cpu_pct': 10, 'disk': {'pct': 85, 'used_gb': 50, 'total_gb': 58},
            'mem': {'pct': 50, 'avail_mb': 900, 'total_mb': 1967, 'swap_pct': 0, 'swap_used_mb': 0, 'swap_total_mb': 2047}})
        sec = status.server_section(s, now)
        levels = {r['name']: r['level'] for r in sec['rows']}
        self.assertEqual(levels['Oxirgi surat'], 'bad')                       # 15 daqiqadan eski — cron to'xtagan
        self.assertEqual(levels['Disk'], 'bad')
        self.assertEqual(levels['Xotira (RAM)'], 'ok')
        self.assertEqual(sec['level'], 'bad')

    def test_backup_files(self):
        now = timezone.now()
        base = Path(TMP)
        (base / 'LAST_OK').write_text((now - timedelta(hours=30)).isoformat())
        (base / 'LAST_OFFSITE').write_text((now - timedelta(hours=2)).isoformat())
        (base / 'RESTORE_TEST').write_text(f'OK {(now - timedelta(days=2)).isoformat()} erp-x.dump: 10 oquvchi')
        rows = status.backup_section(now)['rows']
        self.assertEqual([r['level'] for r in rows], ['bad', 'ok', 'ok'])
        (base / 'RESTORE_TEST').write_text(f'FAIL {now.isoformat()} pg_restore')
        self.assertEqual(status.backup_section(now)['rows'][2]['level'], 'bad')

    def test_quiet_terminal(self):
        org = Organization.objects.create(name='Maktab', kind='school')
        br = Branch.objects.create(organization=org, name='Asosiy')
        now = timezone.now()
        Device.objects.create(name='Kirish-1', direction='in', branch=br, last_seen=now - timedelta(days=4))
        Device.objects.create(name='Kirish-2', direction='in', branch=br, last_seen=now - timedelta(minutes=2))
        rows = status.terminals_section(now)['rows']
        self.assertEqual([r['level'] for r in rows], ['bad', 'ok'])

    def test_incidents_parsed_newest_first(self):
        Path(TMP, 'log').write_text('2026-11-23T02:12:51+00:00 ⚠️ server: muammo\nExam javob bermayapti (HTTP 000)\n'
                                    '2026-11-23T02:13:05+00:00 ✅ server: hammasi joyida\n', encoding='utf-8')
        items = status.incidents()
        self.assertEqual([i['level'] for i in items], ['ok', 'bad'])
        self.assertEqual(items[1]['more'], ['Exam javob bermayapti (HTTP 000)'])


def _watcher():
    import importlib.util
    path = Path(__file__).resolve().parent.parent / 'deploy' / 'droplet' / 'uptime_watch.py'
    spec = importlib.util.spec_from_file_location('uptime_watch', path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


class UptimeWatchStepTests(TestCase):
    """Kuzatuvchi holat mashinasi: 1 xato — jim, 2 ketma-ket — xabar, soatda eslatma, tiklanganda davomiylik."""
    def test_transitions(self):
        w = _watcher()
        st, src = {}, 'eski server'
        bad = [{'target': 'my.spetion.uz', 'ok': False, 'code': 0, 'secs': 10, 'reason': "javob yo'q"}]
        good = [{'target': 'my.spetion.uz', 'ok': True, 'code': 200, 'secs': 0.5, 'reason': ''}]
        self.assertEqual(w.step(st, bad, 1000, src), [])                                   # bitta xato — xabar yo'q
        self.assertEqual(w.step(st, good, 1060, src), [])                                  # tiklandi — uzilish hisoblanmaydi
        self.assertEqual(st['pending'], [])
        w.step(st, bad, 2000, src)
        msgs = w.step(st, bad, 2060, src)
        self.assertEqual(len(msgs), 1)
        self.assertIn('🔴 my.spetion.uz ishlamayapti', msgs[0])
        self.assertEqual(st['pending'], [{'target': 'my.spetion.uz', 'started': 2000, 'ended': None, 'reason': "javob yo'q"}])
        self.assertEqual(w.step(st, bad, 2120, src), [])                                   # davom etmoqda — takror xabar yo'q
        self.assertIn('hali ham', w.step(st, bad, 2060 + 3600, src)[0])                   # soatda bir eslatma
        msgs = w.step(st, good, 2000 + 12 * 60, src)
        self.assertIn('✅ my.spetion.uz tiklandi — 12 daqiqa ishlamadi', msgs[0])
        self.assertEqual(st['pending'], [{'target': 'my.spetion.uz', 'started': 2000, 'ended': 2720, 'reason': "javob yo'q"}])

    def test_slow_counts_as_problem(self):
        w = _watcher()
        from unittest import mock

        class Resp:
            status = 200
            def read(self, n): return b''
            def __enter__(self): return self
            def __exit__(self, *a): return False
        ticks = iter([0.0, 6.5])
        with mock.patch.object(w.urllib.request, 'urlopen', return_value=Resp()), \
                mock.patch.object(w.time, 'monotonic', lambda: next(ticks)):
            r = w.check({'name': 'spetion.uz', 'url': 'https://spetion.uz/'})
        self.assertEqual((r['ok'], r['code'], r['reason']), (False, 200, 'sekin: 6.5 s'))


@override_settings(**OFFLINE)
class UptimeReportTests(TestCase):
    def setUp(self):
        cache.clear()
        import os
        from unittest import mock
        patcher = mock.patch.dict(os.environ, {'UPTIME_TOKEN': 'sir'})
        patcher.start()
        self.addCleanup(patcher.stop)

    def post(self, body, token='sir'):
        import json
        return self.client.post('/ops/uptime/', data=json.dumps(body), content_type='application/json', HTTP_X_UPTIME_TOKEN=token)

    def test_token_required_and_events_upserted(self):
        from .models import UptimeEvent, UptimeWatcher
        body = {'source': 'eski server', 'checks': [{'target': 'my.spetion.uz', 'ok': False, 'code': 0, 'secs': 10, 'reason': "javob yo'q"}],
                'events': [{'target': 'my.spetion.uz', 'started': 1764756000, 'ended': None, 'reason': "javob yo'q"}]}
        self.assertEqual(self.post(body, token='xato').status_code, 403)
        self.assertEqual(self.post(body, token='').status_code, 403)
        self.assertFalse(UptimeWatcher.objects.exists())
        self.assertEqual(self.post(body).status_code, 200)
        body['events'][0]['ended'] = 1764756000 + 600                                       # tiklandi — o'sha hodisa yangilanadi
        body['checks'][0].update(ok=True, code=200, secs=0.4, reason='')
        self.assertEqual(self.post(body).json(), {'ok': True, 'events': 1})
        e = UptimeEvent.objects.get()
        self.assertEqual((e.ended_at - e.started_at).total_seconds(), 600)
        self.assertEqual(UptimeWatcher.objects.get().checks[0]['code'], 200)
        self.assertEqual(self.post({'nope': 1}).status_code, 400)

    def test_status_section(self):
        from .models import UptimeEvent, UptimeWatcher
        now = timezone.now()
        UptimeWatcher.objects.create(source='eski server', last_seen=now - timedelta(minutes=1),
                                     checks=[{'target': 'my.spetion.uz', 'ok': True, 'code': 200, 'secs': 0.4, 'reason': ''}])
        UptimeEvent.objects.create(source='eski server', target='my.spetion.uz', started_at=now - timedelta(hours=2),
                                   ended_at=now - timedelta(hours=2) + timedelta(minutes=72), reason="javob yo'q")
        sec, outages = status.uptime_section(now)
        self.assertEqual(sec['level'], 'ok')
        site = next(r for r in sec['rows'] if r['name'] == 'my.spetion.uz')
        self.assertIn('99.83%', site['value'])                                              # 72 daqiqa / 30 kun
        self.assertIn('1 uzilish (jami 1 soat 12 daqiqa)', site['value'])
        self.assertEqual(outages[0]['minutes'], '1 soat 12 daqiqa')
        UptimeWatcher.objects.update(last_seen=now - timedelta(minutes=30))                  # kuzatuvchi jim — qizil
        self.assertEqual(status.uptime_section(now)[0]['level'], 'bad')
        self.client.force_login(User.objects.create_superuser('tech', password='x'))
        self.assertContains(self.client.get('/panel/tizim/'), 'Oxirgi uzilishlar')
