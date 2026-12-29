"""SMS (Eskiz.uz, 2026-12-18).

Eskiz faqat moderatsiyadan o'tgan matnni yuboradi — matn tasdiqlangan nusxa bilan aynan bir xil bo'lishi kerak. Shuning uchun matnlar
kodda emas, panelda (`SmsTemplate`): founder Eskiz kabinetidagi tasdiqlangan matnni ko'chirib qo'yadi, moderator o'zgaruvchi qilgan
joylarga {ism}, {summa}, {oy}, {tashkilot} yoziladi. Har yuborilgan SMS — `SmsMessage` (navbat ham, jurnal ham)."""
from django.conf import settings
from django.db import models
from django.utils import timezone


class SmsTemplate(models.Model):
    class Kind(models.TextChoices):
        DEBT = 'debt', 'Qarz / to\'lov eslatmasi'
        ABSENT = 'absent', 'Darsga kelmadi'
        OTHER = 'other', 'Boshqa'

    name = models.CharField('Nomi (o\'zingiz uchun)', max_length=100)
    text = models.TextField('Matn', help_text="Eskiz'da tasdiqlangan matn bilan AYNAN bir xil. O'zgaruvchilar: {ism}, {summa}, {oy}, {tashkilot}")
    kind = models.CharField('Turi', max_length=10, choices=Kind.choices, default=Kind.DEBT)
    organization = models.ForeignKey('org.Organization', on_delete=models.CASCADE, null=True, blank=True, related_name='sms_templates',
                                     verbose_name='Tashkilot', help_text="Bo'sh bo'lsa — hamma tashkilot")
    is_active = models.BooleanField('Tasdiqlangan (ishlatsa bo\'ladi)', default=True,
                                    help_text="Eskiz'da hali moderatsiyada bo'lsa — belgilamang")
    # Eskiz'dan tanlab qo'shilgan bo'lsa (22.12): kabinetdagi matn id si va turi (service / reklama)
    eskiz_id = models.PositiveIntegerField('Eskiz matn id', null=True, blank=True, db_index=True, editable=False)
    eskiz_type = models.CharField('Eskiz turi', max_length=12, blank=True, editable=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-is_active', 'kind', 'name']
        verbose_name = 'SMS matni'
        verbose_name_plural = 'SMS matnlari'

    def __str__(self):
        return self.name


class SmsMessage(models.Model):
    class Status(models.TextChoices):
        QUEUED = 'queued', 'Navbatda'
        SENT = 'sent', 'Yuborildi'
        DELIVERED = 'delivered', 'Yetkazildi'
        FAILED = 'failed', 'Yetkazilmadi'

    phone = models.CharField(max_length=15, db_index=True)
    text = models.TextField()
    template = models.ForeignKey(SmsTemplate, on_delete=models.SET_NULL, null=True, blank=True, related_name='messages')
    student = models.ForeignKey('accounts.Student', on_delete=models.SET_NULL, null=True, blank=True, related_name='sms_messages')
    branch = models.ForeignKey('org.Branch', on_delete=models.SET_NULL, null=True, blank=True, related_name='sms_messages')
    batch = models.CharField(max_length=20, blank=True, db_index=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.QUEUED, db_index=True)
    provider_id = models.CharField(max_length=64, blank=True)
    provider_status = models.CharField(max_length=30, blank=True)
    parts = models.PositiveSmallIntegerField(default=1)
    error = models.CharField(max_length=300, blank=True)
    attempts = models.PositiveSmallIntegerField(default=0)
    next_at = models.DateTimeField(default=timezone.now, db_index=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    created_at = models.DateTimeField(default=timezone.now, db_index=True)
    sent_at = models.DateTimeField(null=True, blank=True)
    # ketmagan SMS (29.12, sms/failed.py): yuborgan odamga xabar berilgan va hal qilingan (qayta yuborilgan / yopilgan) vaqti
    notified_at = models.DateTimeField(null=True, blank=True, editable=False)
    handled_at = models.DateTimeField(null=True, blank=True, editable=False)

    class Meta:
        ordering = ['-created_at', '-pk']
        verbose_name = 'SMS'
        verbose_name_plural = 'SMS jurnali'

    def __str__(self):
        return f'{self.phone}: {self.text[:30]}'
