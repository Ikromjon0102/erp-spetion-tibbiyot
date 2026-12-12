from django.conf import settings


def push_key(request):
    return {'push_key': settings.VAPID_PUBLIC_KEY if settings.VAPID_PRIVATE_KEY else ''}
