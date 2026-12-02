from django.contrib.auth.views import redirect_to_login
from django.http import Http404
from django.shortcuts import render

from . import status


def system_status(request):
    """Tizim holati — faqat texnik administrator (superuser). Boshqalar uchun sahifa umuman yo'qdek (404)."""
    if not request.user.is_authenticated:
        return redirect_to_login(request.get_full_path())
    if not (request.user.is_active and request.user.is_superuser):
        raise Http404
    ctx = status.build()
    ctx['nav'] = 'system'
    return render(request, 'panel/system.html', ctx)
