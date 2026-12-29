"""Telegram Bot API bilan ishlash (tashqi kutubxonasiz) va xabar yuborish."""
import hashlib
import hmac
import json
import logging
import threading
import urllib.request

from django.conf import settings

log = logging.getLogger(__name__)


def token():
    return getattr(settings, 'BOT_TOKEN', '') or ''


def app_url(path=''):
    from urllib.parse import quote
    url = getattr(settings, 'SITE_URL', 'https://med.spetion.uz').rstrip('/') + '/tg/app/'
    return url + ('?next=' + quote(path, safe='/') if path else '')


def webhook_secret():
    """Webhook so'rovi haqiqatan Telegramdan kelganini tekshirish uchun (token va SECRET_KEY dan olinadi)."""
    return hmac.new(settings.SECRET_KEY.encode(), b'tg-webhook:' + token().encode(), hashlib.sha256).hexdigest()[:48]


def api(method, **params):
    if not token():
        return None
    req = urllib.request.Request(
        f'https://api.telegram.org/bot{token()}/{method}', data=json.dumps(params).encode(),
        headers={'Content-Type': 'application/json'})
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            return json.load(r)
    except Exception as e:      # tarmoq xatosi asosiy ishni buzmasin
        log.warning('Telegram %s xato: %s', method, str(e).replace(token(), '***'))
        return None


def send(chat_id, text, **extra):
    return api('sendMessage', chat_id=chat_id, text=text, parse_mode='HTML', **extra)


def esc(s):
    return str(s).replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')


def _send_all(chat_ids, text, path=''):
    kb = {'inline_keyboard': [[{'text': 'Batafsil', 'web_app': {'url': app_url(path)}}]]}
    for cid in chat_ids:
        send(cid, text, reply_markup=kb)


def notify(users, text, path='', wait=False):
    """Foydalanuvchilarning bog'langan chatlariga xabar (fonda; token yo'q bo'lsa jim o'tadi)."""
    if not token():
        return
    from .models import TelegramLink
    ids = list(TelegramLink.objects.filter(user__in=list(users)).values_list('chat_id', flat=True))
    if not ids:
        return
    if wait or getattr(settings, 'TELEGRAM_SYNC', False):        # wait — cron: fon oqimi jarayon bilan birga o'lib qolmasin
        _send_all(ids, text, path)
    else:
        threading.Thread(target=_send_all, args=(ids, text, path), daemon=True).start()


def validate_init_data(init_data, max_age=24 * 3600):
    """Mini App initData ni tekshiradi (Telegram hujjatidagi HMAC usuli). To'g'ri bo'lsa user dict, aks holda None."""
    import time
    from urllib.parse import parse_qsl
    if not token() or not init_data:
        return None
    pairs = dict(parse_qsl(init_data, keep_blank_values=True))
    got = pairs.pop('hash', '')
    check = '\n'.join(f'{k}={v}' for k, v in sorted(pairs.items()))
    secret = hmac.new(b'WebAppData', token().encode(), hashlib.sha256).digest()
    if not got or not hmac.compare_digest(hmac.new(secret, check.encode(), hashlib.sha256).hexdigest(), got):
        return None
    try:
        if time.time() - int(pairs.get('auth_date', 0)) > max_age:
            return None
        return json.loads(pairs.get('user', ''))
    except (ValueError, TypeError):
        return None


# ---- ota-onalarni botga ulash (2026-12-20, founder: «keldi» xabari hammaga borsin) ----------------------------------------

def bot_username():
    """Botning @username'i (getMe, bir kunga keshlanadi). Token yo'q yoki tarmoq xatosi — settings.BOT_USERNAME yoki ''."""
    from django.core.cache import cache
    name = cache.get('tg_bot_username')
    if name is None:
        name = ((api('getMe') or {}).get('result') or {}).get('username') or getattr(settings, 'BOT_USERNAME', '')
        cache.set('tg_bot_username', name, 24 * 3600 if name else 600)
    return name


def bot_url():
    name = bot_username()
    return f'https://t.me/{name}' if name else ''


def parent_guide(school=True):
    """Ota-onalarga yuboriladigan qisqa yo'riqnoma (sinf rahbari guruhga tashlaydi). school=False — o'quv markaz/bog'cha matni."""
    name = bot_username()
    link = f'https://t.me/{name}' if name else 'Telegram bot'
    news = ("Farzandingiz maktabga kelganda va uyga ketganda Telegram'ga xabar keladi. Baholar, vazifalar va e'lonlar ham "
            "shu yerga keladi." if school else "Farzandingizning baholari, vazifalari va e'lonlar Telegram'ga keladi.")
    return ("Hurmatli ota-onalar!\n\n" + news + " Ulanish uchun:\n\n"
            f"1. Botni oching: {link}\n"
            "2. «Start» (Boshlash) tugmasini bosing.\n"
            "3. «📱 Telefon raqamni yuborish» tugmasini bosing.\n\n"
            "Tayyor! Bot farzandingiz ismini ko'rsatadi. Agar Telegram boshqa raqamda bo'lsa, "
            + ("sinf rahbariga" if school else "administratorga") + " yozing.")


def linked_parent_ids():
    from .models import TelegramLink
    return TelegramLink.objects.values('user_id')


def with_telegram(students):
    """Kamida bitta ota-onasi botga ulangan o'quvchilar."""
    return students.filter(parents__in=linked_parent_ids()).distinct()


def without_telegram(students):
    """Hech bir ota-onasi botga ulanmagan o'quvchilar."""
    from accounts.models import Student
    return students.exclude(pk__in=Student.objects.filter(parents__in=linked_parent_ids()).values('pk'))
