#!/usr/bin/env python3
"""Tashqi kuzatuv: boshqa serverdagi saytlarni har daqiqada tekshiradi (cron), Telegramga xabar beradi va ERP ga yozadi.

Ikki server bir-birini kuzatadi (TODO «Tizim holati 2-qism»):
  eski server (164.90.162.22)  ->  my.spetion.uz
  yangi server (46.101.207.23) ->  spetion.uz, exam.spetion.uz
Qoida: ketma-ket 2 tekshiruvda javob yo'q / kutilmagan HTTP kod / 5 soniyadan sekin -> «ishlamayapti» xabari;
tiklanganda — «N daqiqa ishlamadi»; uzoq davom etsa — har soatda eslatma. Har ishga tushishda natija va hodisalar
ERP ga yuboriladi (/ops/uptime/, X-Uptime-Token) — «Tizim holati» sahifasidagi «Tashqi kuzatuv» bo'limi. ERP ga yetib
bo'lmasa hodisalar navbatda qoladi va keyingi safar yuboriladi.

Faqat standart kutubxona (eski serverda xotira tor). Sozlama: /etc/spetion-uptime.json (root, 600):
  {"source": "eski server", "targets": [{"name": "my.spetion.uz", "url": "https://my.spetion.uz/login/"}],
   "report_url": "https://my.spetion.uz/ops/uptime/", "report_host": "", "token": "..."}
Telegram: /root/.spetion-alert (ALERT_BOT_TOKEN=..., ALERT_CHAT_ID=...) — healthcheck bilan bir xil.
Cron: * * * * * root /usr/bin/python3 /usr/local/bin/spetion-uptime-watch
"""
import json
import os
import ssl
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

CONF = os.environ.get('UPTIME_CONF', '/etc/spetion-uptime.json')
ALERT_CONF = os.environ.get('UPTIME_ALERT_CONF', '/root/.spetion-alert')
STATE_DIR = os.environ.get('UPTIME_STATE', '/var/lib/spetion-uptime')
TIMEOUT = 10
SLOW = 5.0
FAILS_TO_ALERT = 2
REMIND_EVERY = 3600
MAX_PENDING = 200


def check(target):
    """Bitta sayt: {'target', 'ok', 'code', 'secs', 'reason'}."""
    codes = target.get('codes') or [200]
    req = urllib.request.Request(target['url'], headers={'User-Agent': 'spetion-uptime/1'})
    t0 = time.monotonic()
    code, reason = 0, ''
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT, context=ssl.create_default_context()) as r:
            code = r.status
            r.read(1024)
    except urllib.error.HTTPError as e:
        code = e.code
    except Exception as e:  # noqa: BLE001 — tarmoq xatolarining hammasi «javob yo'q»
        reason = f"javob yo'q ({type(e).__name__}: {str(e)[:80]})"
    secs = round(time.monotonic() - t0, 2)
    ok = code in codes
    if code and not ok:
        reason = f'HTTP {code}'
    elif ok and secs > SLOW:
        ok, reason = False, f'sekin: {secs} s'
    return {'target': target['name'], 'ok': ok, 'code': code, 'secs': secs, 'reason': reason}


def minutes(seconds):
    m = max(1, round(seconds / 60))
    return f'{m // 60} soat {m % 60} daqiqa' if m >= 60 else f'{m} daqiqa'


def _queue(state, event):
    pending = [e for e in state['pending'] if not (e['target'] == event['target'] and e['started'] == event['started'])]
    pending.append(event)
    state['pending'] = pending[-MAX_PENDING:]


def step(state, results, now, source):
    """Holat mashinasi (sof funksiya — testlanadi). state o'zgaradi; qaytaradi: Telegram xabarlari ro'yxati."""
    state.setdefault('targets', {})
    state.setdefault('pending', [])
    out = []
    for r in results:
        t = state['targets'].setdefault(r['target'], {'fails': 0, 'first_fail': None, 'down_since': None, 'reason': '', 'reminded': None})
        if not r['ok']:
            t['fails'] += 1
            t['first_fail'] = t['first_fail'] or now
            t['reason'] = r['reason']
            if t['fails'] >= FAILS_TO_ALERT and t['down_since'] is None:
                t['down_since'], t['reminded'] = t['first_fail'], now
                out.append(f"🔴 {r['target']} ishlamayapti\nSabab: {r['reason']}\nTekshiruv: {source}")
                _queue(state, {'target': r['target'], 'started': t['down_since'], 'ended': None, 'reason': r['reason']})
            elif t['down_since'] is not None and now - (t['reminded'] or now) >= REMIND_EVERY:
                t['reminded'] = now
                out.append(f"⚠️ {r['target']} hali ham ishlamayapti — {minutes(now - t['down_since'])}\nSabab: {r['reason']}")
        else:
            if t['down_since'] is not None:
                out.append(f"✅ {r['target']} tiklandi — {minutes(now - t['down_since'])} ishlamadi\nTekshiruv: {source}")
                _queue(state, {'target': r['target'], 'started': t['down_since'], 'ended': now, 'reason': t['reason']})
            t.update({'fails': 0, 'first_fail': None, 'down_since': None, 'reason': '', 'reminded': None})
    return out


def _env(path):
    out = {}
    try:
        for line in open(path, encoding='utf-8'):
            if '=' in line and not line.lstrip().startswith('#'):
                k, v = line.strip().split('=', 1)
                out[k.strip()] = v.strip().strip('"\'')
    except OSError:
        pass
    return out


def telegram(text, alert):
    token, chat = alert.get('ALERT_BOT_TOKEN'), alert.get('ALERT_CHAT_ID')
    if not (token and chat):
        return False
    data = urllib.parse.urlencode({'chat_id': chat, 'text': text}).encode()
    try:
        urllib.request.urlopen(f'https://api.telegram.org/bot{token}/sendMessage', data=data, timeout=10).close()
        return True
    except Exception:  # noqa: BLE001
        return False


def report(conf, results, state):
    url, token = conf.get('report_url'), conf.get('token')
    if not (url and token):
        return False
    body = json.dumps({'source': conf['source'], 'checks': results, 'events': state['pending']}).encode()
    headers = {'Content-Type': 'application/json', 'X-Uptime-Token': token, 'User-Agent': 'spetion-uptime/1'}
    if conf.get('report_host'):
        headers['Host'] = conf['report_host']
    try:
        with urllib.request.urlopen(urllib.request.Request(url, data=body, headers=headers), timeout=10) as r:
            if 200 <= r.status < 300:
                state['pending'] = []
                return True
    except Exception:  # noqa: BLE001 — ERP ishlamasa navbat saqlanadi
        pass
    return False


def main():
    conf = json.load(open(CONF, encoding='utf-8'))
    os.makedirs(STATE_DIR, exist_ok=True)
    import fcntl                                          # faqat Linux (testlar Windows'da ham ishlaydi)
    lock = open(os.path.join(STATE_DIR, 'lock'), 'w')
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)      # oldingi ishga tushish tugamagan bo'lsa — o'tkazib yuboramiz
    except OSError:
        return 0
    path = os.path.join(STATE_DIR, 'state.json')
    try:
        state = json.load(open(path, encoding='utf-8'))
    except (OSError, ValueError):
        state = {}
    results = [check(t) for t in conf['targets']]
    now = int(time.time())
    messages = step(state, results, now, conf['source'])
    alert = _env(ALERT_CONF)
    with open(os.path.join(STATE_DIR, 'log'), 'a', encoding='utf-8') as log:
        for m in messages:
            sent = telegram(m, alert)
            log.write(f"{time.strftime('%Y-%m-%dT%H:%M:%S%z')} {'' if sent else '[yuborilmadi] '}{m.replace(chr(10), ' | ')}\n")
    report(conf, results, state)
    tmp = path + '.tmp'
    with open(tmp, 'w', encoding='utf-8') as f:
        json.dump(state, f)
    os.replace(tmp, path)
    return 0


if __name__ == '__main__':
    sys.exit(main())
