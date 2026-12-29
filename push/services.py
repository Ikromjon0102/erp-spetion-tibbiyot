"""Web Push yuborish (pywebpush, VAPID). Kalitlar .env da: VAPID_PUBLIC_KEY, VAPID_PRIVATE_KEY.

Kalit yo'q bo'lsa hammasi jim o'tadi (Telegram'dagi kabi). Yuborish fonda (thread), testlarda — darhol (PUSH_SYNC).
Qurilma obunani bekor qilgan bo'lsa (404/410) obuna o'chiriladi.
"""
import json
import logging
import threading

from django.conf import settings
from django.utils import timezone

from .models import Subscription

log = logging.getLogger(__name__)
TTL = 24 * 3600          # qurilma o'chiq bo'lsa, bildirishnoma 1 kungacha kutib turadi


def enabled():
    return bool(settings.VAPID_PUBLIC_KEY and settings.VAPID_PRIVATE_KEY)


def _send_one(sub, payload):
    from pywebpush import WebPushException, webpush
    try:
        webpush({'endpoint': sub.endpoint, 'keys': {'p256dh': sub.p256dh, 'auth': sub.auth}}, payload,
                vapid_private_key=settings.VAPID_PRIVATE_KEY, vapid_claims={'sub': settings.VAPID_SUBJECT},
                ttl=TTL, timeout=10)
    except WebPushException as e:
        code = getattr(e.response, 'status_code', None)
        if code in (404, 410):            # obuna bekor qilingan / eskirgan
            Subscription.objects.filter(pk=sub.pk).delete()
        else:
            log.warning('push %s: %s', sub.pk, code or e)
        return False
    except Exception as e:                # tarmoq xatosi — boshqalarga yuborishda davom etamiz
        log.warning('push %s: %s', sub.pk, e)
        return False
    Subscription.objects.filter(pk=sub.pk).update(last_sent_at=timezone.now())
    return True


def _send_all(subs, payload):
    for s in subs:
        _send_one(s, payload)


def send(users, title, body='', url='/', tag='', wait=False):
    """Foydalanuvchilarning barcha qurilmalariga bildirishnoma. Obunasi borlar soni qaytadi.
    `wait` — cron buyruqlari uchun: fon oqimi jarayon bilan birga o'lib qolmasin."""
    if not enabled():
        return 0
    subs = list(Subscription.objects.filter(user__in=list(users), user__is_active=True))
    if not subs:
        return 0
    payload = json.dumps({'title': title[:120], 'body': body[:400], 'url': url, 'tag': tag}, ensure_ascii=False)
    if wait or getattr(settings, 'PUSH_SYNC', False):
        _send_all(subs, payload)
    else:
        threading.Thread(target=_send_all, args=(subs, payload), daemon=True).start()
    return len({s.user_id for s in subs})


def device_name(user_agent):
    ua = user_agent or ''
    for key, name in (('iPhone', 'iPhone'), ('iPad', 'iPad'), ('Android', 'Android'), ('Windows', 'Windows'),
                      ('Macintosh', 'Mac'), ('Linux', 'Linux')):
        if key in ua:
            os_name = name
            break
    else:
        os_name = ''
    for key, name in (('Edg/', 'Edge'), ('OPR/', 'Opera'), ('YaBrowser', 'Yandex'), ('Firefox', 'Firefox'),
                      ('Chrome', 'Chrome'), ('Safari', 'Safari')):
        if key in ua:
            return f'{os_name} · {name}'.strip(' ·')
    return os_name
