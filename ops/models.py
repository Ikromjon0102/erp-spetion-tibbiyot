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
