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
