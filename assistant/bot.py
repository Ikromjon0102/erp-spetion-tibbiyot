"""Botdagi yordamchi: tugmalar (AI'siz) va erkin savol (AI). `tgbot.bot.handle` ruxsati bor odamning xabarini shu yerga beradi."""
import logging
import threading

from django.conf import settings
from django.core.cache import cache
from django.db import connection

from tgbot.services import api, send

from . import ai, reports

BUTTONS = {'📊 Bugun': lambda u: reports.render(reports.day(u)),
           '💰 Oylik tushum': lambda u: reports.render(reports.month(u)),
           '🔴 Qarzdorlar': lambda u: reports.render(reports.debtors(u)),
           '⚠️ Ketishi mumkin': lambda u: reports.render(reports.risk(u)),
           '🖥 Tizim holati': lambda u: reports.render(reports.system(u))}
HELP = ("👋 <b>Yordamchi</b>\n\nPastdagi tugmani bosing yoki savolingizni oddiy so'z bilan yozing, masalan: "
        "«Markazda shu oy qancha tushdi?», «Tibbiyotda eng katta 3 qarzdor kim?»\n\n"
        "Har kuni 08:00 da qisqa xulosa keladi. Yordamchi faqat ko'rsatadi, hech narsani o'zgartirmaydi.")
LIMIT = 4000            # Telegram bitta xabarga 4096 belgi qabul qiladi
LOCK = 180
PARENT_BUTTONS = {'📍 Bugun', '📝 Baholar', '🔑 Parolni tiklash'}      # telefonda qolib ketgan oddiy bot tugmalari — AI'ga ketmasin


def keyboard(user):
    names = [b for b in BUTTONS if user.is_superuser or b != '🖥 Tizim holati']
    return {'keyboard': [[{'text': t} for t in names[i:i + 2]] for i in range(0, len(names), 2)], 'resize_keyboard': True}


def chunks(text):
    """Uzun matn qator chegarasida bo'linadi (har qatorning HTML teglari o'zida yopilgan)."""
    part = ''
    for line in text.split('\n'):
        if part and len(part) + len(line) + 1 > LIMIT:
            yield part
            part = ''
        part = f'{part}\n{line}' if part else line[:LIMIT]
    if part.strip():
        yield part


def reply(chat_id, user, text):
    for part in chunks(text):
        send(chat_id, part, reply_markup=keyboard(user))


def _answer(chat_id, user, make, key):
    try:
        api('sendChatAction', chat_id=chat_id, action='typing')
        reply(chat_id, user, make())
    except Exception:
        logging.getLogger(__name__).exception('yordamchi xato')
        send(chat_id, "Hisobotni tayyorlab bo'lmadi. Birozdan keyin qayta urinib ko'ring.")
    finally:
        cache.delete(key)
        if not getattr(settings, 'TELEGRAM_SYNC', False):
            connection.close()


def handle(chat_id, user, text):
    """True — xabar shu yerda ko'rildi. Buyruqlar (/chiqish va h.k.) odatdagi botga qoladi."""
    if text in PARENT_BUTTONS and user.children.exists():
        return False
    if text == '/start' or text in PARENT_BUTTONS:
        reply(chat_id, user, HELP)
        return True
    if not text or text.startswith('/'):
        return False
    make = (lambda: BUTTONS[text](user)) if text in BUTTONS else (lambda: ai.ask(user, text))
    key = f'assistant-busy:{user.pk}'
    if not cache.add(key, 1, LOCK):              # bitta savol tugamaguncha ikkinchisi boshlanmaydi
        send(chat_id, "Oldingi savol ustida ishlayapman, bir oz kuting.")
        return True
    if getattr(settings, 'TELEGRAM_SYNC', False):
        _answer(chat_id, user, make, key)
    else:                                        # Telegram webhook javobini kutib qolmasin
        threading.Thread(target=_answer, args=(chat_id, user, make, key), daemon=True).start()
    return True
