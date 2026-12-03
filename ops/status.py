"""«Tizim holati» sahifasi uchun bo'limlar: har biri yashil / sariq / qizil (ok / warn / bad) yoki kulrang (off — ma'lumot yo'q).

Suratlar (HealthSample) — har 5 daqiqada cron; SSL, Telegram webhook va zaxira fayllari — sahifa ochilganda (keshda).
O'quvchi/ota-ona ma'lumoti ko'rsatilmaydi: faqat sonlar, xizmat va qurilma nomlari.
"""
import re
import socket
import ssl
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, time, timedelta
from pathlib import Path

from django.conf import settings
from django.core.cache import cache
from django.db.models import Count, Q
from django.utils import timezone
from django.utils.dateparse import parse_datetime

from . import collect
from .models import HealthSample, UptimeEvent, UptimeWatcher

RANK = {'off': 0, 'ok': 1, 'warn': 2, 'bad': 3}
LABEL = {'ok': 'Joyida', 'warn': 'Diqqat', 'bad': 'Muammo', 'off': "Ma'lumot yo'q"}

STALE_MINUTES = 15               # oxirgi surat bundan eski — kuzatuv to'xtagan
DISK_WARN, DISK_BAD = 70, 80
MEM_WARN, MEM_BAD = 80, 90
BACKUP_HOURS = 26
SSL_WARN_DAYS, SSL_BAD_DAYS = 30, 14
LESSON_FROM, LESSON_TO = time(7, 30), time(17, 0)
TERMINAL_QUIET_MINUTES = 30
WATCHER_STALE_MINUTES = 10       # tashqi kuzatuvchi bundan ko'p jim — o'zi to'xtagan yoki bu serverga yeta olmayapti
UPTIME_DAYS = 30


def worst(levels):
    levels = [x for x in levels if x]
    return max(levels, key=RANK.get) if levels else 'off'


def level(value, warn, bad):
    if value is None:
        return 'off'
    return 'bad' if value >= bad else 'warn' if value >= warn else 'ok'


def ago(dt, now=None):
    """'5 daqiqa oldin' — qisqa, odam o'qiydigan."""
    if not dt:
        return '—'
    secs = int(((now or timezone.now()) - dt).total_seconds())
    if secs < 90:
        return 'hozirgina'
    if secs < 3600:
        return f'{secs // 60} daqiqa oldin'
    if secs < 48 * 3600:
        return f'{secs // 3600} soat oldin'
    return f'{secs // 86400} kun oldin'


def duration(seconds):
    if seconds is None:
        return '—'
    d, h, m = seconds // 86400, seconds % 86400 // 3600, seconds % 3600 // 60
    return f'{d} kun {h} soat' if d else f'{h} soat {m} daqiqa' if h else f'{m} daqiqa'


def section(key, title, rows, note=''):
    return {'key': key, 'title': title, 'rows': rows, 'note': note, 'level': worst(r['level'] for r in rows)}


def row(name, value, lvl='ok', hint=''):
    return {'name': name, 'value': value, 'level': lvl, 'hint': hint, 'label': LABEL[lvl]}


# ---------------------------------------------------------------- server (oxirgi surat)

def server_section(sample, now):
    if not sample:
        return section('server', 'Server', [row('Kuzatuv', "Hali surat yo'q — cron `collect_health` sozlanmagan", 'bad')])
    d, rows = sample.data, []
    age = now - sample.at
    rows.append(row('Oxirgi surat', ago(sample.at, now), 'bad' if age > timedelta(minutes=STALE_MINUTES) else 'ok',
                    "Har 5 daqiqada yangilanadi; 15 daqiqadan eski bo'lsa cron to'xtagan"))
    rows.append(row('CPU', f"{d['cpu_pct']}%" if d.get('cpu_pct') is not None else '—', level(d.get('cpu_pct'), 80, 95)))
    ld = d.get('load')
    if ld:
        rows.append(row('Load (1 / 5 / 15 daq)', f"{ld['1']} / {ld['5']} / {ld['15']}  ·  {ld['cpus']} yadro",
                        level(ld['5'] / ld['cpus'], 1.0, 2.0), "5 daqiqalik load yadrolar sonidan oshsa — sariq, 2 baravar — qizil"))
    m = d.get('mem')
    if m:
        rows.append(row('Xotira (RAM)', f"{m['pct']}%  ·  bo'sh {m['avail_mb']} / {m['total_mb']} MB", level(m['pct'], MEM_WARN, MEM_BAD)))
        rows.append(row('Swap', f"{m['swap_used_mb']} / {m['swap_total_mb']} MB", level(m['swap_pct'], 30, 70)))
    k = d.get('disk')
    if k:
        rows.append(row('Disk', f"{k['pct']}%  ·  {k['used_gb']} / {k['total_gb']} GB", level(k['pct'], DISK_WARN, DISK_BAD)))
    if d.get('uptime') is not None:
        rows.append(row('Server yoqilganiga', duration(d['uptime'])))
    return section('server', 'Server', rows)


def services_section(sample, now):
    svc = (sample.data.get('services') if sample else None) or {}
    if not svc:
        return section('services', 'Xizmatlar', [row('systemd', "Ma'lumot yo'q (kompyuterda yoki surat yo'q)", 'off')])
    rows = []
    for name, s in svc.items():
        since = parse_datetime(s['since']) if s.get('since') else None
        if s.get('state') != 'active':
            lvl, value = 'bad', f"{s.get('state')} ({s.get('sub', '')})"
        else:
            up = int((now - since).total_seconds()) if since else None
            lvl, value = ('warn' if s.get('restarts') else 'ok'), f"ishlayapti · {duration(up)}" if up is not None else 'ishlayapti'
        if s.get('restarts'):
            value += f" · {s['restarts']} marta o'zi qayta yongan"
        rows.append(row(name, value, lvl))
    return section('services', 'Xizmatlar', rows)


def database_section(sample):
    db = sample.data.get('db') if sample else None
    if not db:
        return section('db', 'Baza', [row('PostgreSQL', "Ma'lumot yo'q", 'off')]), []
    rows = [row('Hajmi', f"{db['size_mb']} MB"), row('Ulanishlar', str(db['conns']), level(db['conns'], 60, 90))]
    return section('db', 'Baza', rows), collect.biggest_tables()


# ---------------------------------------------------------------- zaxira

def _file_time(path):
    try:
        text = Path(path).read_text(encoding='utf-8').strip()
    except OSError:
        return None, ''
    dt = parse_datetime(text.split()[0]) if text else None
    return dt, text


def backup_section(now):
    base = Path(getattr(settings, 'OPS_BACKUP_DIR', '/var/backups/spetion'))
    if not base.exists():
        return section('backup', 'Zaxira', [row('Papka', f"{base} topilmadi", 'off')])
    rows = []
    ok, _ = _file_time(base / 'LAST_OK')
    lvl = 'bad' if not ok or now - ok > timedelta(hours=BACKUP_HOURS) else 'ok'
    dumps = sorted(base.glob('erp-*.dump'), key=lambda p: p.stat().st_mtime)
    size = f" · ERP {dumps[-1].stat().st_size / 1024 / 1024:.1f} MB" if dumps else ''
    rows.append(row('Oxirgi nusxa (har kecha 02:30)', (ago(ok, now) + size) if ok else "yo'q", lvl, '26 soatdan eski — qizil'))
    off, _ = _file_time(base / 'LAST_OFFSITE')
    rows.append(row('Telegramga yuborilgan (shifrlangan)', ago(off, now) if off else "yo'q",
                    'bad' if not off or now - off > timedelta(hours=BACKUP_HOURS) else 'ok'))
    rt, text = _file_time(base / 'RESTORE_TEST') if (base / 'RESTORE_TEST').exists() else (None, '')
    if text.startswith('FAIL'):
        rows.append(row('Tiklash sinovi (yakshanba)', text[:160], 'bad'))
    else:
        parts = text.split(None, 2)
        when = parse_datetime(parts[1]) if len(parts) > 1 else None
        rows.append(row('Tiklash sinovi (yakshanba)', f"{ago(when, now)} · {parts[2] if len(parts) > 2 else ''}" if when else "hali o'tmagan",
                        'warn' if not when or now - when > timedelta(days=8) else 'ok', "8 kundan eski — sariq"))
    return section('backup', 'Zaxira', rows)


# ---------------------------------------------------------------- tashqi: SSL, Telegram

def _ssl_days(host):
    try:
        ctx = ssl.create_default_context()
        with socket.create_connection((host, 443), timeout=5) as sock, ctx.wrap_socket(sock, server_hostname=host) as s:
            end = ssl.cert_time_to_seconds(s.getpeercert()['notAfter'])
        return int((end - timezone.now().timestamp()) // 86400), ''
    except Exception as e:            # tarmoq, muddati o'tgan sertifikat va h.k.
        return None, str(e)[:120]


def ssl_rows():
    hosts = getattr(settings, 'OPS_SSL_HOSTS', [])
    result = cache.get('ops:ssl')
    if result is None:
        with ThreadPoolExecutor(max(1, len(hosts))) as ex:
            result = dict(zip(hosts, ex.map(_ssl_days, hosts)))
        cache.set('ops:ssl', result, 6 * 3600)
    rows = []
    for host in hosts:
        days, err = result.get(host, (None, ''))
        if days is None:
            rows.append(row(f'SSL · {host}', f"tekshirib bo'lmadi: {err}", 'bad'))
        else:
            rows.append(row(f'SSL · {host}', f'{days} kun qoldi', 'bad' if days < SSL_BAD_DAYS else 'warn' if days < SSL_WARN_DAYS else 'ok'))
    return rows


def webhook_row(now):
    info = cache.get('ops:webhook')
    if info is None:
        from tgbot import services
        resp = services.api('getWebhookInfo') if services.token() else None
        info = (resp or {}).get('result') or {}
        cache.set('ops:webhook', info, 600)
    if not info:
        return row('Telegram bot', "BOT_TOKEN yo'q yoki Telegram javob bermadi", 'bad')
    pending, err_at = info.get('pending_update_count', 0), info.get('last_error_date')
    err_dt = datetime.fromtimestamp(err_at, tz=timezone.get_current_timezone()) if err_at else None
    value = f"{info.get('url') or 'webhook yo`q'} · navbatda {pending}"
    lvl = 'bad' if not info.get('url') else 'ok'
    if err_dt and now - err_dt < timedelta(hours=1):
        value += f" · xato {ago(err_dt, now)}: {info.get('last_error_message', '')[:80]}"
        lvl = worst([lvl, 'warn'])
    if pending > 50:
        lvl = worst([lvl, 'warn'])
    return row('Telegram bot', value, lvl)


def external_section(now):
    return section('external', 'Tashqi', ssl_rows() + [webhook_row(now)])


# ---------------------------------------------------------------- tashqi kuzatuv (boshqa serverdan, har daqiqa)

def _downtime(events, start, now):
    total = 0
    for e in events:
        a, b = max(e.started_at, start), min(e.ended_at or now, now)
        if b > a:
            total += (b - a).total_seconds()
    return total


def uptime_section(now):
    """Saytlar holati (boshqa serverdagi kuzatuvchi tekshiradi) va 30 kunlik ishlash foizi. Qaytaradi (bo'lim, oxirgi uzilishlar)."""
    start = now - timedelta(days=UPTIME_DAYS)
    rows = []
    events = list(UptimeEvent.objects.filter(Q(ended_at__isnull=True) | Q(ended_at__gte=start)))
    for w in UptimeWatcher.objects.all():
        stale = now - w.last_seen > timedelta(minutes=WATCHER_STALE_MINUTES)
        rows.append(row(f'Kuzatuvchi: {w.source}', f'oxirgi xabar {ago(w.last_seen, now)}', 'bad' if stale else 'ok',
                        "Xabar kelmayapti: kuzatuvchi server o'chgan yoki bu serverga yeta olmayapti" if stale else ''))
        for c in w.checks:
            mine = [e for e in events if e.source == w.source and e.target == c['target']]
            down = _downtime(mine, start, now)
            pct = 100 * (1 - down / (UPTIME_DAYS * 86400))
            is_open = any(e.ended_at is None for e in mine)
            value = (f"HTTP {c['code'] or '—'} · {c['secs']} s · {UPTIME_DAYS} kunda {pct:.2f}% · "
                     f"{len(mine)} uzilish{f' (jami {duration(int(down))})' if mine else ''}")
            lvl = 'bad' if is_open or not c['ok'] else 'ok'
            rows.append(row(c['target'], value, lvl, c['reason'] if not c['ok'] else ''))
    note = ("Har daqiqada boshqa serverdan tekshiriladi; ketma-ket 2 marta javob yo'q yoki 5 soniyadan sekin bo'lsa — Telegramga xabar, "
            "tiklanganda — necha daqiqa ishlamagani. Ikkala server bir vaqtda o'chsa (masalan hisob to'xtatilsa) xabar kelmaydi.")
    recent = sorted(events, key=lambda e: e.started_at, reverse=True)[:10]
    outages = [{'target': e.target, 'source': e.source, 'started': e.started_at, 'ended': e.ended_at, 'reason': e.reason,
                'minutes': duration(int(((e.ended_at or now) - e.started_at).total_seconds()))} for e in recent]
    return section('uptime', 'Tashqi kuzatuv', rows or [row('Kuzatuvchi', "hali xabar yo'q", 'off')], note), outages


# ---------------------------------------------------------------- terminallar va agentlar

def lesson_time(now):
    local = timezone.localtime(now)
    return local.weekday() < 6 and LESSON_FROM <= local.time() <= LESSON_TO


def terminals_section(now):
    from access.models import Agent, Device
    start = timezone.localtime(now).replace(hour=0, minute=0, second=0, microsecond=0)
    devices = (Device.objects.filter(is_active=True).select_related('branch__organization')
               .annotate(today=Count('events', filter=Q(events__occurred_at__gte=start)))
               .order_by('branch__organization_id', 'branch_id', 'name'))
    in_lessons = lesson_time(now)
    rows = []
    for d in devices:
        where = f"{d.branch.organization.name} · {d.name}" if d.branch_id else d.name
        quiet = not d.last_seen or now - d.last_seen > timedelta(minutes=TERMINAL_QUIET_MINUTES)
        if not d.last_seen or now - d.last_seen > timedelta(days=3):
            lvl = 'bad'
        elif quiet and in_lessons:
            lvl = 'warn'
        else:
            lvl = 'ok'
        rows.append(row(where, f"oxirgi xabar {ago(d.last_seen, now)} · bugun {d.today} skan", lvl))
    for a in Agent.objects.filter(is_active=True).select_related('branch__organization'):
        lvl = 'ok' if a.online else ('warn' if in_lessons else 'ok')
        rows.append(row(f"Agent · {a.branch}", f"{'onlayn' if a.online else 'oflayn'} · v{a.version or '?'} · {ago(a.last_seen_at, now)}", lvl))
    note = "Dars vaqtida (Du–Sh 07:30–17:00) 30 daqiqa jim terminal — sariq; 3 kundan beri jim — qizil."
    return section('terminals', 'Terminallar va agentlar', rows or [row('Qurilmalar', "yo'q", 'off')], note)


# ---------------------------------------------------------------- hodisalar (healthcheck jurnali)

ENTRY = re.compile(r'^(\d{4}-\d\d-\d\dT[\d:]+[+-]\d\d:\d\d) (.*)$')


def incidents(limit=12):
    path = Path(getattr(settings, 'OPS_HEALTH_LOG', '/var/lib/spetion-health/log'))
    try:
        lines = path.read_text(encoding='utf-8').splitlines()
    except OSError:
        return []
    items = []
    for line in lines:
        m = ENTRY.match(line)
        if m:
            items.append({'at': parse_datetime(m.group(1)), 'text': m.group(2), 'more': []})
        elif items and line.strip():
            items[-1]['more'].append(line.strip())
    for it in items:
        it['level'] = 'ok' if it['text'].startswith('✅') else 'bad'
    return items[-limit:][::-1]


# ---------------------------------------------------------------- grafiklar

METRICS = [
    ('cpu', 'CPU', '%', lambda d: d.get('cpu_pct')),
    ('mem', 'Xotira (RAM)', '%', lambda d: (d.get('mem') or {}).get('pct')),
    ('disk', 'Disk', '%', lambda d: (d.get('disk') or {}).get('pct')),
    ('load', 'Load (5 daq)', '', lambda d: (d.get('load') or {}).get('5')),
]
LIMITS = {'cpu': 95, 'mem': MEM_BAD, 'disk': DISK_BAD}


def series(now, days):
    """{metric: [[epoch_ms, qiymat], ...]} — 1 kun: har surat; 7 kun: soatlik o'rtacha."""
    samples = HealthSample.objects.filter(at__gte=now - timedelta(days=days)).order_by('at').values_list('at', 'data')
    buckets = {}
    for at, data in samples:
        key = at.replace(minute=0, second=0, microsecond=0) if days > 1 else at
        for name, _, _, get in METRICS:
            value = get(data)
            if value is not None:
                buckets.setdefault(name, {}).setdefault(key, []).append(value)
    out = {}
    for name, *_ in METRICS:
        pts = buckets.get(name, {})
        out[name] = [[int(k.timestamp() * 1000), round(sum(v) / len(v), 2)] for k, v in sorted(pts.items())]
    return out


def charts(now, sample):
    cpus = ((sample.data.get('load') or {}).get('cpus') if sample else None) or 1
    meta = [{'key': k, 'title': t, 'unit': u, 'limit': LIMITS.get(k, cpus if k == 'load' else None)} for k, t, u, _ in METRICS]
    return {'meta': meta, 'day': series(now, 1), 'week': series(now, 7)}


def build(now=None):
    now = now or timezone.now()
    sample = HealthSample.objects.first()
    db_section, tables = database_section(sample)
    uptime, outages = uptime_section(now)
    sections = [server_section(sample, now), services_section(sample, now), db_section,
                backup_section(now), external_section(now), uptime, terminals_section(now)]
    overall = worst(s['level'] for s in sections)
    return {'sections': sections, 'overall': overall, 'overall_label': LABEL[overall], 'tables': tables,
            'incidents': incidents(), 'charts': charts(now, sample), 'sample': sample, 'outages': outages}
