"""Server ko'rsatkichlarini o'qish (Linux /proc, systemctl, PostgreSQL). Hammasi oddiy foydalanuvchi (erp) huquqi bilan ishlaydi.

Har funksiya xato bo'lsa None qaytaradi — kompyuterda (Windows, SQLite) ham sahifa ochiladi, faqat bo'limlar «ma'lumot yo'q».
"""
import os
import shutil
import subprocess
from datetime import datetime, timezone as dt_tz

from django.conf import settings
from django.db import connection

MB = 1024 * 1024
GB = 1024 * MB


def _read(path):
    try:
        with open(path, encoding='utf-8') as f:
            return f.read()
    except OSError:
        return None


def cpu_counters():
    """/proc/stat dan umumiy va bo'sh (idle+iowait) vaqt — ikki surat orasidagi farqdan CPU foizi chiqadi."""
    text = _read('/proc/stat')
    if not text:
        return None
    parts = [int(x) for x in text.splitlines()[0].split()[1:]]
    idle = parts[3] + (parts[4] if len(parts) > 4 else 0)
    return {'total': sum(parts[:8]), 'idle': idle}


def cpu_percent(prev, cur):
    if not (prev and cur):
        return None
    dt, di = cur['total'] - prev['total'], cur['idle'] - prev['idle']
    if dt <= 0:
        return None
    return round(max(0.0, min(100.0, 100.0 * (1 - di / dt))), 1)


def memory():
    text = _read('/proc/meminfo')
    if not text:
        return None
    kv = {}
    for line in text.splitlines():
        key, _, rest = line.partition(':')
        kv[key] = int(rest.split()[0]) * 1024 if rest.split() else 0
    total, avail = kv.get('MemTotal', 0), kv.get('MemAvailable', 0)
    stotal, sfree = kv.get('SwapTotal', 0), kv.get('SwapFree', 0)
    return {
        'total_mb': round(total / MB), 'avail_mb': round(avail / MB),
        'pct': round(100 * (total - avail) / total, 1) if total else None,
        'swap_total_mb': round(stotal / MB), 'swap_used_mb': round((stotal - sfree) / MB),
        'swap_pct': round(100 * (stotal - sfree) / stotal, 1) if stotal else 0.0,
    }


def disk(path='/'):
    try:
        u = shutil.disk_usage(path if os.path.exists(path) else os.getcwd())
    except OSError:
        return None
    return {'total_gb': round(u.total / GB, 1), 'used_gb': round(u.used / GB, 1), 'pct': round(100 * u.used / u.total, 1)}


def load():
    try:
        one, five, fifteen = os.getloadavg()
    except (AttributeError, OSError):
        return None
    return {'1': round(one, 2), '5': round(five, 2), '15': round(fifteen, 2), 'cpus': os.cpu_count() or 1}


def uptime_seconds():
    text = _read('/proc/uptime')
    return int(float(text.split()[0])) if text else None


def _systemd_time(value):
    """'@1764697508' (--timestamp=unix) yoki 'Wed 2026-12-02 17:45:08 UTC' -> ISO (UTC); bo'sh bo'lsa None.
    Django jarayonida TZ=Asia/Tashkent bo'ladi — shuning uchun systemctl'dan unix vaqt so'raladi va TZ=UTC beriladi."""
    value = (value or '').strip()
    if not value or value == 'n/a':
        return None
    if value.startswith('@') and value[1:].isdigit():
        return datetime.fromtimestamp(int(value[1:]), tz=dt_tz.utc).isoformat()
    try:
        return datetime.strptime(value.rsplit(' ', 1)[0], '%a %Y-%m-%d %H:%M:%S').replace(tzinfo=dt_tz.utc).isoformat()
    except ValueError:
        return None


def services(names=None):
    names = names or getattr(settings, 'OPS_SERVICES', [])
    if not names or not shutil.which('systemctl'):
        return None
    out = {}
    for name in names:
        try:
            r = subprocess.run(['systemctl', 'show', '--timestamp=unix', name, '-p', 'ActiveState,SubState,ActiveEnterTimestamp,NRestarts'],
                               capture_output=True, text=True, timeout=5, env={**os.environ, 'TZ': 'UTC'})
        except (OSError, subprocess.SubprocessError):
            out[name] = {'state': 'unknown'}
            continue
        kv = dict(line.split('=', 1) for line in r.stdout.splitlines() if '=' in line)
        out[name] = {'state': kv.get('ActiveState', 'unknown'), 'sub': kv.get('SubState', ''),
                     'since': _systemd_time(kv.get('ActiveEnterTimestamp')),
                     'restarts': int(kv['NRestarts']) if kv.get('NRestarts', '').isdigit() else 0}
    return out


def database():
    if connection.vendor != 'postgresql':
        return None
    try:
        with connection.cursor() as c:
            c.execute('select pg_database_size(current_database()), '
                      '(select count(*) from pg_stat_activity where datname = current_database())')
            size, conns = c.fetchone()
    except Exception:
        return None
    return {'size_mb': round(size / MB, 1), 'conns': conns}


def biggest_tables(limit=8):
    if connection.vendor != 'postgresql':
        return []
    try:
        with connection.cursor() as c:
            c.execute('select relname, pg_total_relation_size(relid), n_live_tup from pg_stat_user_tables '
                      'order by pg_total_relation_size(relid) desc limit %s', [limit])
            return [{'name': n, 'mb': round(s / MB, 1), 'rows': r} for n, s, r in c.fetchall()]
    except Exception:
        return []


def snapshot(prev_cpu=None):
    """Bitta surat. prev_cpu — oldingi suratdagi CPU hisoblagichlari (foizni hisoblash uchun)."""
    cpu = cpu_counters()
    return {
        'cpu': cpu, 'cpu_pct': cpu_percent(prev_cpu, cpu),
        'mem': memory(), 'disk': disk(), 'load': load(), 'uptime': uptime_seconds(),
        'services': services(), 'db': database(),
    }
