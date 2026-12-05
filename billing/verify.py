"""Chek haqiqiyligi: termal chekdagi QR kod → ochiq tekshiruv sahifasi (kirishsiz).

Havola `/c/<pk>-<imzo>/`: imzo — SECRET_KEY bilan HMAC (12 belgi), raqamni o'zgartirib boshqa chekni ochib bo'lmaydi.
Sahifada shaxsiy ma'lumot minimal: o'quvchi familiyasi va ismining bosh harfi, summa, sana, tashkilot, holat.
QR — reportlab ichidagi kodlovchi (yangi kutubxona kerak emas), SVG chop etishda tiniq chiqadi.
"""
import hmac

from django.utils.crypto import salted_hmac
from django.utils.html import format_html
from django.utils.safestring import mark_safe

SALT = 'billing.receipt-verify'


def _sig(pk):
    return salted_hmac(SALT, str(pk)).hexdigest()[:12]


def receipt_token(payment):
    return f'{payment.pk}-{_sig(payment.pk)}'


def payment_pk(token):
    """Imzo to'g'ri bo'lsa — to'lov pk, aks holda None."""
    pk, _, sig = (token or '').partition('-')
    if not pk.isdigit() or not hmac.compare_digest(sig, _sig(int(pk))):
        return None
    return int(pk)


def qr_svg(text, size_mm=17):
    """QR kod SVG (bitta <path>, 1 modul = 1 birlik, atrofida 1 modul oq hoshiya — lenta o.zi oq)."""
    from reportlab.graphics.barcode.qrencoder import QRCode, QRErrorCorrectLevel
    qr = QRCode(None, QRErrorCorrectLevel.M)
    qr.addData(text)
    qr.make()
    n, q = qr.getModuleCount(), 1
    d = ''.join(f'M{c + q} {r + q}h1v1h-1z' for r in range(n) for c in range(n) if qr.isDark(r, c))
    w = n + 2 * q
    return format_html(
        '<svg class="qr" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {w}" width="{s}mm" height="{s}mm" '
        'shape-rendering="crispEdges" role="img" aria-label="Chekni tekshirish QR kodi">'
        '<rect width="{w}" height="{w}" fill="#fff"/><path d="{d}" fill="#000"/></svg>',
        w=w, s=size_mm, d=mark_safe(d))
