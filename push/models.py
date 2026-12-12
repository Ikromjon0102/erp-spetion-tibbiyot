"""Brauzer bildirishnomalari (Web Push): qurilma obunalari va yuborilgan eslatmalar."""
from django.conf import settings
from django.db import models


class Subscription(models.Model):
    """Bitta qurilma/brauzer obunasi. Foydalanuvchida bir nechta bo'lishi mumkin (telefon, kompyuter)."""
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='push_subscriptions',
                             verbose_name='Foydalanuvchi')
    endpoint = models.URLField('Manzil', max_length=1000, unique=True)
    p256dh = models.CharField(max_length=200)
    auth = models.CharField(max_length=100)
    device = models.CharField('Qurilma', max_length=120, blank=True)
    created_at = models.DateTimeField('Yoqilgan', auto_now_add=True)
    last_sent_at = models.DateTimeField('Oxirgi yuborilgan', null=True, blank=True)

    class Meta:
        verbose_name = 'Bildirishnoma obunasi'
        verbose_name_plural = 'Bildirishnoma obunalari'
        ordering = ['-created_at']

    def __str__(self):
        return f'{self.user} — {self.device or "qurilma"}'


class StageReminder(models.Model):
    """Bosqich tugashi eslatmasi yuborilgani (bir guruh × tugash sanasi × «necha kun qoldi» — bir marta)."""
    group = models.ForeignKey('academics.Group', on_delete=models.CASCADE, related_name='stage_reminders', verbose_name='Guruh')
    ends_on = models.DateField('Bosqich tugaydi')
    days_left = models.SmallIntegerField('Necha kun qolgan')
    sent_at = models.DateTimeField('Yuborilgan', auto_now_add=True)

    class Meta:
        verbose_name = 'Bosqich eslatmasi'
        verbose_name_plural = 'Bosqich eslatmalari'
        constraints = [models.UniqueConstraint(fields=['group', 'ends_on', 'days_left'], name='uniq_stage_reminder')]

    def __str__(self):
        return f'{self.group} — {self.days_left} kun ({self.ends_on:%d.%m.%Y})'
