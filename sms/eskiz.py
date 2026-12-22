"""Eskiz.uz SMS shlyuzi (notify.eskiz.uz). Kirish: .env dagi ESKIZ_EMAIL va ESKIZ_PASSWORD (kabinet → SMS → SMS shlyuz:
«Email (Login)» va «Yashirin kalit»). Token 30 kun amal qiladi — keshda saqlanadi, 401 bo'lsa qayta olinadi."""
import requests
from django.conf import settings
from django.core.cache import cache

BASE = 'https://notify.eskiz.uz/api'
TOKEN_KEY = 'eskiz-token'
TIMEOUT = 20


class EskizError(Exception):
    pass


def configured():
    return bool(getattr(settings, 'ESKIZ_EMAIL', '') and getattr(settings, 'ESKIZ_PASSWORD', ''))


def _login():
    try:
        r = requests.post(f'{BASE}/auth/login', data={'email': settings.ESKIZ_EMAIL, 'password': settings.ESKIZ_PASSWORD}, timeout=TIMEOUT)
    except requests.RequestException as e:
        raise EskizError(f"Eskiz'ga ulanib bo'lmadi: {type(e).__name__}")
    if r.status_code != 200:
        raise EskizError(f"Eskiz'ga kirib bo'lmadi (HTTP {r.status_code}) — .env dagi ESKIZ_EMAIL / ESKIZ_PASSWORD ni tekshiring")
    token = ((r.json() or {}).get('data') or {}).get('token')
    if not token:
        raise EskizError("Eskiz token bermadi")
    cache.set(TOKEN_KEY, token, 25 * 86400)
    return token


def _call(method, path, **kw):
    if not configured():
        raise EskizError("Eskiz sozlanmagan (.env: ESKIZ_EMAIL, ESKIZ_PASSWORD)")
    for fresh in (False, True):
        token = (cache.get(TOKEN_KEY) if not fresh else None) or _login()
        try:
            r = requests.request(method, f'{BASE}{path}', headers={'Authorization': f'Bearer {token}'}, timeout=TIMEOUT, **kw)
        except requests.RequestException as e:
            raise EskizError(f"Eskiz'ga ulanib bo'lmadi: {type(e).__name__}")
        if r.status_code == 401 and not fresh:
            cache.delete(TOKEN_KEY)
            continue
        return r
    return r


def _message(r):
    try:
        body = r.json()
    except ValueError:
        return f'HTTP {r.status_code}'
    msg = body.get('message') if isinstance(body, dict) else None
    if isinstance(msg, dict):
        msg = '; '.join(f'{k}: {v}' for k, v in msg.items())
    return f'{msg or body}'[:250]


def send(phone, text, ref=''):
    """-> Eskiz xabar id si. Xato bo'lsa EskizError (matn tasdiqlanmagan, balans yetmaydi va h.k.)."""
    data = {'mobile_phone': phone, 'message': text, 'from': getattr(settings, 'ESKIZ_FROM', '4546')}
    if getattr(settings, 'ESKIZ_CALLBACK_URL', ''):
        data['callback_url'] = settings.ESKIZ_CALLBACK_URL
    r = _call('POST', '/message/sms/send', data=data)
    if r.status_code not in (200, 201):
        raise EskizError(_message(r))
    body = r.json() or {}
    return str(body.get('id') or (body.get('data') or {}).get('id') or '')


def status(provider_id):
    """-> Eskiz holati (DELIVRD, UNDELIV, REJECTD, EXPIRED, TRANSMTD, WAITING ...) yoki ''."""
    r = _call('GET', f'/message/sms/status_by_id/{provider_id}')
    if r.status_code != 200:
        return ''
    data = (r.json() or {}).get('data') or {}
    return str(data.get('status') or '').upper()


def balance():
    """-> balans (so'm) yoki None."""
    try:
        r = _call('GET', '/user/get-limit')
    except EskizError:
        return None
    if r.status_code != 200:
        return None
    data = (r.json() or {}).get('data') or {}
    value = data.get('balance')
    try:
        return int(float(value))
    except (TypeError, ValueError):
        return None


VAR_RE = __import__('re').compile(r'%[a-z]\{')     # Eskiz o'zgaruvchisi: %w{1,15}, %d{1,2}


def templates():
    """Kabinetdagi matnlar -> [{'id', 'text', 'status', 'vars'}] (status: service / reklama — tasdiqlangan; boshqasi — moderatsiya
    yoki rad etilgan). Xato bo'lsa EskizError."""
    r = _call('GET', '/user/templates')
    if r.status_code != 200:
        raise EskizError(f"Eskiz matnlar ro'yxatini bermadi: {_message(r)}")
    body = r.json() or {}
    items = body.get('result') or body.get('data') or [] if isinstance(body, dict) else body
    if isinstance(items, dict):
        items = items.get('data') or []
    out = []
    for t in items:
        text = (t.get('template') or t.get('original_text') or '').strip()
        if t.get('id') and text:
            out.append({'id': int(t['id']), 'text': text, 'status': str(t.get('status') or '').lower(), 'vars': bool(VAR_RE.search(text))})
    return out
