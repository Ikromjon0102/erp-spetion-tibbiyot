from django.conf import settings
from django.db import models


class AssistantAccess(models.Model):
    """Botdagi yordamchidan kim foydalanadi. Ro'yxatda bo'lishning o'zi yetmaydi: «maktab egasi» yoki texnik admin ham bo'lishi kerak."""
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='assistant_access')
    digest = models.BooleanField('Har kuni 08:00 xulosa', default=True)
    digest_sent_on = models.DateField(null=True, blank=True, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Yordamchi ruxsati'
        verbose_name_plural = 'Yordamchi ruxsatlari'

    def __str__(self):
        return str(self.user)


class AiQuestion(models.Model):
    """AI savollari jurnali va xarajat hisobi. Javobda o'quvchi ismi o'rnida belgi ([O123]) turadi — ism AI'ga ham, bu yerga ham yozilmaydi."""
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name='+')
    question = models.TextField('Savol')
    answer = models.TextField('Javob', blank=True)
    tools = models.CharField('Hisobotlar', max_length=300, blank=True)
    model = models.CharField(max_length=60, blank=True)
    tokens_in = models.PositiveIntegerField(default=0)
    tokens_out = models.PositiveIntegerField(default=0)
    cost = models.DecimalField('Narxi, $', max_digits=9, decimal_places=5, default=0)
    error = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['-created_at', '-pk']
        verbose_name = 'AI savoli'
        verbose_name_plural = 'AI savollari'
