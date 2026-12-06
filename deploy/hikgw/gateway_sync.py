"""Serverda `manage.py shell` ga uzatiladi (2026-12-06 sinov; prod kodiga deploy qilinmagan): ISUP bilan gateway'ga
ulangan terminallarga yuklanmagan rasmlarni gateway orqali yuboradi. Oddiy `access.sync.sync_device` ishlaydi —
faqat qurilma mijozi `GatewayClient` bilan almashtiriladi, FaceSync odatdagidek yoziladi.

Oldiga `access/gateway.py` manbasi qo'shiladi (prodda hali yo'q). Ishga tushirish — deploy/hikgw/README.md.
Muhit: HIKGW_PASS (gateway admin), HIKGW_ISUP (JSON: {pk: {devIndex, ...}}), HIKGW_COMMIT=1 bo'lsa yuboradi."""
import json as _jsonmod
import os as _os

from access import sync as _sync
from access.models import Device as _Device

_GW = 'http://127.0.0.1:8088'
_PW = _os.environ['HIKGW_PASS']
_KEYS = _jsonmod.loads(_os.environ['HIKGW_ISUP'])
_COMMIT = _os.environ.get('HIKGW_COMMIT') == '1'

_online = {d['devIndex']: d['online'] for d in GatewayAdmin(_GW, 'admin', _PW).devices()}  # noqa: F821
for _pk, _k in sorted(_KEYS.items()):
    _d = _Device.objects.get(pk=int(_pk))
    _on = _online.get(_k['devIndex'])
    print(_pk, _d.name, 'online' if _on else 'OFFLINE', 'kutilmoqda:', _sync.pending_count(_d))
    if not _on:
        continue
    _c = GatewayClient(_GW, 'admin', _PW, _k['devIndex'])  # noqa: F821
    print('   terminalda (odam, yuz):', _c.user_count())
    if _COMMIT:
        _orig = _sync.Client
        _sync.Client = lambda device, c=_c: c
        try:
            print('   natija:', _sync.sync_device(_d))
        finally:
            _sync.Client = _orig
        print('   terminalda endi:', _c.user_count(), 'kutilmoqda:', _sync.pending_count(_d))
