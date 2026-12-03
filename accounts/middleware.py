from django.shortcuts import redirect

EXEMPT_PREFIXES = ('/parol/', '/logout/', '/static/', '/api/')


class ForcePasswordChangeMiddleware:
    """Bir martalik parol bilan kirgan foydalanuvchi yangi parol qo'ymaguncha boshqa sahifaga o'ta olmaydi."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = request.user
        if user.is_authenticated and user.must_change_password and not request.path.startswith(EXEMPT_PREFIXES):
            return redirect('change_password')
        return self.get_response(request)


TRUSTED_PROXIES = {'127.0.0.1', '::1'}


class RealIPMiddleware:
    """nginx orqasida REMOTE_ADDR doim 127.0.0.1 — haqiqiy IP `X-Real-IP` da (nginx proxy_params o'zi qo'yadi).
    Faqat so'rov ishonchli proksidan (localhost) kelganda olinadi: gunicorn faqat 127.0.0.1 da tinglaydi, tashqaridan sarlavhani
    soxtalashtirib bo'lmaydi. Bu login blokini (accounts.views) va faoliyat jurnalidagi IP ni har foydalanuvchiga alohida qiladi."""

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        real = request.META.get('HTTP_X_REAL_IP', '').strip()
        if real and request.META.get('REMOTE_ADDR') in TRUSTED_PROXIES:
            request.META['REMOTE_ADDR'] = real[:64]
        return self.get_response(request)
