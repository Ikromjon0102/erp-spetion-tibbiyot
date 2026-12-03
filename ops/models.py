from django.db import models


class HealthSample(models.Model):
    """Har 5 daqiqada olinadigan server surati (CPU, xotira, disk, xizmatlar, baza). 30 kun saqlanadi.
    Faqat texnik ko'rsatkichlar — o'quvchi/ota-ona ma'lumoti yozilmaydi."""
    at = models.DateTimeField(db_index=True)
    data = models.JSONField(default=dict)

    class Meta:
        ordering = ['-at']
        verbose_name = 'Server surati'
        verbose_name_plural = 'Server suratlari'

    def __str__(self):
        return f'{self.at:%Y-%m-%d %H:%M}'


class UptimeWatcher(models.Model):
    """Tashqi kuzatuvchi (boshqa serverdagi `uptime_watch.py`): oxirgi xabari va tekshiruv natijalari (sayt, HTTP kod, javob vaqti)."""
    source = models.CharField('Kuzatuvchi', max_length=60, unique=True)
    last_seen = models.DateTimeField()
    checks = models.JSONField(default=list)

    class Meta:
        ordering = ['source']
        verbose_name = 'Tashqi kuzatuvchi'
        verbose_name_plural = 'Tashqi kuzatuvchilar'

    def __str__(self):
        return self.source


class UptimeEvent(models.Model):
    """Sayt uzilishi: ketma-ket 2 tekshiruvda javob yo'q yoki sekin (> 5 s). `ended_at` bo'sh — hali davom etmoqda."""
    source = models.CharField('Kuzatuvchi', max_length=60)
    target = models.CharField('Sayt', max_length=60, db_index=True)
    started_at = models.DateTimeField(db_index=True)
    ended_at = models.DateTimeField(null=True, blank=True)
    reason = models.CharField('Sabab', max_length=200, blank=True)

    class Meta:
        ordering = ['-started_at']
        verbose_name = 'Uzilish'
        verbose_name_plural = 'Uzilishlar'
        constraints = [models.UniqueConstraint(fields=['source', 'target', 'started_at'], name='uniq_uptime_event')]

    def __str__(self):
        return f'{self.target} {self.started_at:%Y-%m-%d %H:%M}'
