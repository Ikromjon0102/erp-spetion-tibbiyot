import hmac
import json
import os
from datetime import datetime, timezone as dt_timezone

from django.contrib.auth.views import redirect_to_login
from django.http import Http404, JsonResponse
from django.shortcuts import render
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from . import status
from .models import UptimeEvent, UptimeWatcher


def system_status(request):
    """Tizim holati — faqat texnik administrator (superuser). Boshqalar uchun sahifa umuman yo'qdek (404)."""
    if not request.user.is_authenticated:
        return redirect_to_login(request.get_full_path())
    if not (request.user.is_active and request.user.is_superuser):
        raise Http404
    ctx = status.build()
    ctx['nav'] = 'system'
    return render(request, 'panel/system.html', ctx)


MAX_BODY = 64 * 1024


@csrf_exempt
@require_POST
def uptime_report(request):
    """Tashqi kuzatuvchi xabari (deploy/droplet/uptime_watch.py). Sarlavha `X-Uptime-Token` = .env dagi UPTIME_TOKEN.
    Tana (JSON): {"source": "...", "checks": [{"target", "ok", "code", "secs", "reason"}], "events": [{"target", "started", "ended", "reason"}]}
    Vaqtlar — unix soniya. Hodisa (source, target, started) bo'yicha yangilanadi — qayta yuborish xavfsiz."""
    token = os.environ.get('UPTIME_TOKEN', '')
    given = request.headers.get('X-Uptime-Token', '')
    if not token or not hmac.compare_digest(token, given):
        return JsonResponse({'ok': False}, status=403)
    if len(request.body) > MAX_BODY:
        return JsonResponse({'ok': False, 'error': 'katta'}, status=413)
    try:
        data = json.loads(request.body)
        source = str(data['source'])[:60]
        checks = [{'target': str(c.get('target', ''))[:60], 'ok': bool(c.get('ok')), 'code': int(c.get('code') or 0),
                   'secs': round(float(c.get('secs') or 0), 2), 'reason': str(c.get('reason') or '')[:200]}
                  for c in data.get('checks', [])[:20]]
        events = data.get('events', [])[:200]
    except (ValueError, KeyError, TypeError, AttributeError):
        return JsonResponse({'ok': False, 'error': 'format'}, status=400)
    now = timezone.now()
    UptimeWatcher.objects.update_or_create(source=source, defaults={'last_seen': now, 'checks': checks})

    def ts(value):
        return datetime.fromtimestamp(float(value), tz=dt_timezone.utc) if value not in (None, '') else None
    saved = 0
    for e in events:
        try:
            started = ts(e['started'])
            UptimeEvent.objects.update_or_create(
                source=source, target=str(e['target'])[:60], started_at=started,
                defaults={'ended_at': ts(e.get('ended')), 'reason': str(e.get('reason') or '')[:200]})
            saved += 1
        except (ValueError, KeyError, TypeError, OverflowError):
            continue
    return JsonResponse({'ok': True, 'events': saved})
