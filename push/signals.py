"""E'lon chiqqanda — qabul qiluvchilarning bildirishnoma yoqilgan qurilmalariga."""
from django.db.models.signals import post_save
from django.dispatch import receiver

from notices.models import Announcement

from . import services


@receiver(post_save, sender=Announcement)
def on_announcement(sender, instance, created, **kw):
    if not created or instance.title.startswith('[Sinov]') or not services.enabled():
        return
    from notices.services import recipients_of
    services.send(recipients_of(instance), f"📢 {instance.title}", instance.body, '/elonlar/', tag=f'elon-{instance.pk}')
