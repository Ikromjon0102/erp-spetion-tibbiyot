"""Maktab imtihonlari (qog'ozda olinadi, natija tizimga kiritiladi; founder, 2026-12-12).
Imtihon kuni — tashkilot bo'yicha (har 2 haftada shanba). Ustoz o'zi dars beradigan sinf va fan uchun savollar sonini va
har o'quvchi nechta topganini kiritadi (dushanba 17:00 gacha). Zavuch/rahbar tasdiqlagach ota-onaga ko'rinadi. Jurnalga (Grade) yozilmaydi.
Chorak imtihoni (2026-12-25) — zavuch ochadigan, bir necha kunlik `ExamDay` (`quarter`, `end_date`); platformada topshiradigan sinflar
(`online_groups`) qog'oz ro'yxatiga chiqmaydi."""
from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

MAX_QUESTIONS = 200


class ExamDay(models.Model):
    organization = models.ForeignKey('org.Organization', on_delete=models.CASCADE, related_name='exam_days', verbose_name='Tashkilot')
    date = models.DateField('Imtihon kuni')
    quarter = models.PositiveSmallIntegerField('Chorak', null=True, blank=True, choices=[(n, f'{n}-chorak') for n in range(1, 5)],
                                               help_text="Bo'sh — oddiy (2 haftalik) imtihon")
    end_date = models.DateField('Oxirgi kuni', null=True, blank=True, help_text='Faqat chorak imtihoni')
    online_groups = models.ManyToManyField('academics.Group', blank=True, related_name='+', verbose_name='Platformada topshiradigan sinflar')
    deadline = models.DateTimeField('Ustozlar kiritish muddati')
    cancelled = models.BooleanField("Imtihon bo'lmadi", default=False)
    approved_at = models.DateTimeField('Tasdiqlangan', null=True, blank=True)
    approved_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')

    class Meta:
        ordering = ['-date']
        constraints = [models.UniqueConstraint(fields=['organization', 'date'], name='uniq_exam_day')]
        verbose_name = 'Imtihon kuni'
        verbose_name_plural = 'Imtihon kunlari'

    def __str__(self):
        return f'{self.organization} · {self.title}'

    @property
    def period(self):
        if self.end_date and self.end_date != self.date:
            return f'{self.date:%d.%m}–{self.end_date:%d.%m.%Y}'
        return f'{self.date:%d.%m.%Y}'

    @property
    def title(self):
        return f'{self.quarter}-chorak imtihoni ({self.period})' if self.quarter else f'{self.period} imtihoni'

    @property
    def approved(self):
        return self.approved_at is not None


class ExamSheet(models.Model):
    """Bir sinf, bir fan: savollar soni. Natijalar — ExamResult."""
    day = models.ForeignKey(ExamDay, on_delete=models.CASCADE, related_name='sheets')
    group = models.ForeignKey('academics.Group', on_delete=models.CASCADE, related_name='exam_sheets', verbose_name='Sinf')
    subject = models.ForeignKey('academics.Subject', on_delete=models.CASCADE, related_name='exam_sheets', verbose_name='Fan')
    questions = models.PositiveSmallIntegerField('Savollar soni', validators=[MinValueValidator(1), MaxValueValidator(MAX_QUESTIONS)])
    entered_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['group__name', 'subject__name']
        constraints = [models.UniqueConstraint(fields=['day', 'group', 'subject'], name='uniq_exam_sheet')]
        verbose_name = 'Imtihon varag\'i'
        verbose_name_plural = 'Imtihon varaqlari'

    def __str__(self):
        return f'{self.day} · {self.group} · {self.subject}'


class ExamResult(models.Model):
    sheet = models.ForeignKey(ExamSheet, on_delete=models.CASCADE, related_name='results')
    student = models.ForeignKey('accounts.Student', on_delete=models.CASCADE, related_name='exam_results')
    correct = models.PositiveSmallIntegerField("To'g'ri javoblar", null=True, blank=True)
    absent = models.BooleanField('Kelmagan', default=False)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['sheet', 'student'], name='uniq_exam_result')]
        verbose_name = 'Imtihon natijasi'
        verbose_name_plural = 'Imtihon natijalari'

    @property
    def percent(self):
        if self.absent or self.correct is None or not self.sheet.questions:
            return None
        return round(100 * self.correct / self.sheet.questions)
