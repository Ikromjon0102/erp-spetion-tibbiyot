import json

from django.contrib.auth.decorators import login_required
from django.http import JsonResponse
from django.views.decorators.http import require_POST

from . import services
from .models import Subscription


def _json(request):
    try:
        return json.loads(request.body or b'{}')
    except ValueError:
        return {}


@login_required
@require_POST
def subscribe(request):
    """Brauzer obunasini saqlaydi (qurilma boshqa hisobga o'tgan bo'lsa — yangi egasiga)."""
    data = _json(request)
    endpoint, keys = (data.get('endpoint') or '').strip(), data.get('keys') or {}
    if not endpoint.startswith('https://') or len(endpoint) > 1000 or not keys.get('p256dh') or not keys.get('auth'):
        return JsonResponse({'ok': False}, status=400)
    Subscription.objects.update_or_create(endpoint=endpoint, defaults={
        'user': request.user, 'p256dh': keys['p256dh'][:200], 'auth': keys['auth'][:100],
        'device': services.device_name(request.headers.get('User-Agent'))[:120]})
    if data.get('hello'):
        services.send([request.user], '🔔 Bildirishnomalar yoqildi',
                      "E'lonlar va eslatmalar endi shu qurilmaga keladi.", '/', tag='hello')
    return JsonResponse({'ok': True})


@login_required
@require_POST
def unsubscribe(request):
    endpoint = (_json(request).get('endpoint') or '').strip()
    Subscription.objects.filter(user=request.user, endpoint=endpoint).delete()
    return JsonResponse({'ok': True})
