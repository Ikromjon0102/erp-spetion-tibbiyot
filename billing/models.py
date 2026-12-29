from datetime import date

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import IntegrityError, models, transaction
from django.utils import timezone


# Namuna matn: haqiqiy rekvizitlar panel -> To'lovlar -> Sozlamalar'da kiritiladi. Raqamlar ataylab nol — bu hisobga pul o'tmaydi.
PAY_INFO_SAMPLE = """NAMUNA — haqiqiy rekvizitlar bilan almashtiring
Qabul qiluvchi: «Spetion» xususiy maktabi MChJ
Hisob raqam: 0000 0000 0000 0000 0000
Bank: «Namuna bank» ATB, MFO 00000
STIR (INN): 000 000 000
To'lov maqsadi: o'quvchining familiyasi, ismi va sinfi
Naqd to'lov: maktab kassasi, Du–Sha 9:00–17:00"""


class BillingSettings(models.Model):
    """Tashkilot uchun moliya sozlamasi (har tashkilotda bittadan): oylik narx, to'lov muddati va hisob boshlanadigan oy.
    Guruhda o'z narxi (`Group.monthly_price`) bo'lsa, o'sha narx qo'llanadi."""
    organization = models.OneToOneField('org.Organization', on_delete=models.CASCADE, null=True, blank=True,
                                        related_name='billing_settings', verbose_name='Tashkilot')
    monthly_price = models.DecimalField('Oylik narx (so\'m)', max_digits=12, decimal_places=0, default=0)
    due_day = models.PositiveSmallIntegerField("To'lov muddati (oyning nechanchi kunigacha)", default=10,
                                               validators=[MinValueValidator(1), MaxValueValidator(28)])
    billing_start = models.DateField("Hisob boshlanadigan oy", null=True, blank=True,
                                     help_text="Shu oydan boshlab o'quvchilarga hisob yoziladi (oyning 1-sanasi)")
    pay_info = models.TextField("To'lov yo'riqnomasi (rekvizitlar)", blank=True, default=PAY_INFO_SAMPLE,
                                help_text="Ota-ona ilovasida «To'lov» bo'limida ko'rsatiladi. Bo'sh qoldirilsa ko'rinmaydi")

    @property
    def pay_info_is_sample(self):
        return self.pay_info.strip() == PAY_INFO_SAMPLE.strip()

    class Meta:
        verbose_name = 'Moliya sozlamalari'
        verbose_name_plural = 'Moliya sozlamalari'

    @classmethod
    def get(cls, organization=None):
        """Tashkilot sozlamasi; ko'rsatilmasa — asosiy (birinchi) tashkilotniki. Yangi tashkilotda narx 0 (hisob yozilmaydi)."""
        from org.models import default_branch
        default_org = default_branch().organization
        organization = organization or default_org
        obj = cls.objects.filter(organization=organization).first()
        if obj is None and organization.pk == default_org.pk:      # tashkilotga bog'lanmagan eski yozuv — asosiy tashkilotniki
            obj = cls.objects.filter(organization__isnull=True).first()
            if obj:
                obj.organization = organization
                obj.save(update_fields=['organization'])
        if obj is None:
            obj = cls.objects.create(organization=organization, billing_start=timezone.localdate().replace(day=1))
        return obj

    def __str__(self):
        return f'Oylik narx: {self.monthly_price}'


class Discount(models.Model):
    """Chegirma turi (katalog): nomi va foizi. Standart holatda hech kimda chegirma yo'q — kerakli o'quvchiga biriktiriladi."""
    organization = models.ForeignKey('org.Organization', on_delete=models.PROTECT, null=True, blank=True, related_name='discounts',
                                     verbose_name='Tashkilot', help_text="Bo'sh bo'lsa, hamma tashkilotda ishlatiladi")
    name = models.CharField('Nomi', max_length=100)
    percent = models.DecimalField('Foiz (%)', max_digits=5, decimal_places=2,
                                  validators=[MinValueValidator(0), MaxValueValidator(100)])
    description = models.CharField('Izoh', max_length=200, blank=True,
                                   help_text="Masalan: oilada 2 va undan ko'p farzand o'qisa")
    is_active = models.BooleanField('Faol', default=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-percent', 'name']
        constraints = [models.UniqueConstraint(fields=['organization', 'name'], name='uniq_discount_name_per_org')]
        verbose_name = 'Chegirma'
        verbose_name_plural = 'Chegirmalar'

    def __str__(self):
        return f'{self.name} (−{self.percent:g}%)'


class StudentDiscount(models.Model):
    """O'quvchiga biriktirilgan chegirma. Bir necha chegirma bo'lsa, eng kattasi qo'llanadi."""
    student = models.ForeignKey('accounts.Student', on_delete=models.CASCADE, related_name='discounts')
    discount = models.ForeignKey(Discount, on_delete=models.PROTECT, related_name='assignments')
    valid_from = models.DateField('Qaysi oydan', null=True, blank=True)
    valid_to = models.DateField('Qaysi oygacha (shu oy ham)', null=True, blank=True)
    note = models.CharField('Sabab / izoh', max_length=200, blank=True)
    assigned_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name='+')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        verbose_name = "O'quvchi chegirmasi"
        verbose_name_plural = "O'quvchi chegirmalari"

    def covers(self, month):
        return (self.valid_from is None or self.valid_from <= month) and (self.valid_to is None or month <= self.valid_to)

    def __str__(self):
        return f'{self.student} — {self.discount}'


class Charge(models.Model):
    """Bir oy uchun hisoblangan summa. Hisoblangan paytdagi narx va chegirma saqlanadi (keyin narx o'zgarsa, eski oy o'zgarmaydi)."""
    student = models.ForeignKey('accounts.Student', on_delete=models.CASCADE, related_name='charges')
    # bo'sh — asosiy guruh/sinf hisobi; to'ldirilgan — qo'shimcha guruh (academics.Enrollment) hisobi
    group = models.ForeignKey('academics.Group', on_delete=models.SET_NULL, null=True, blank=True, related_name='extra_charges',
                              verbose_name="Qo'shimcha guruh")
    month = models.DateField('Oy (1-sana)')
    base_price = models.DecimalField('Asosiy narx', max_digits=12, decimal_places=0)
    discount_percent = models.DecimalField('Chegirma (%)', max_digits=5, decimal_places=2, default=0)
    discount_label = models.CharField('Chegirma izohi', max_length=200, blank=True)
    amount = models.DecimalField("To'lanadigan summa", max_digits=12, decimal_places=0)
    # Chala oy (kelgan oy yoki muzlatish): hisoblangan kunlar / oydagi kunlar. Bo'sh — to'liq oy.
    days = models.PositiveSmallIntegerField('Hisoblangan kunlar', null=True, blank=True)
    month_days = models.PositiveSmallIntegerField('Oydagi kunlar', null=True, blank=True)
    cancelled = models.BooleanField('Bekor qilingan', default=False)
    cancel_reason = models.CharField(max_length=200, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['month']
        constraints = [
            models.UniqueConstraint(fields=['student', 'month'], condition=models.Q(group__isnull=True), name='uniq_charge_main'),
            models.UniqueConstraint(fields=['student', 'month', 'group'], condition=models.Q(group__isnull=False), name='uniq_charge_extra'),
        ]
        verbose_name = 'Oylik hisob'
        verbose_name_plural = 'Oylik hisoblar'

    @property
    def partial(self):
        return self.days is not None and self.month_days is not None and self.days < self.month_days

    @property
    def days_label(self):
        """«26/30 kun» — chala oy bo'lsa (ota-ona va panelda ko'rinadi)."""
        return f'{self.days}/{self.month_days} kun' if self.partial else ''

    def __str__(self):
        return f'{self.student} {self.month:%Y-%m}: {self.amount}'


class Freeze(models.Model):
    """O'qishni muzlatish (o'quv markaz va maktablar): shu kunlar oylik hisobdan chiqariladi (kalendar kun bo'yicha). Eng uzog'i 14 kun."""
    MAX_DAYS = 14
    KINDS = ('center', 'school')        # qaysi tashkilotlarda (Organization.Kind); maktablar — 2026-12-29

    student = models.ForeignKey('accounts.Student', on_delete=models.CASCADE, related_name='freezes')
    start = models.DateField('Qaysi kundan')
    end = models.DateField('Qaysi kungacha (shu kun ham)')
    note = models.CharField('Sabab', max_length=200, blank=True)
    created_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-start']
        verbose_name = 'Muzlatish'
        verbose_name_plural = 'Muzlatishlar'

    @classmethod
    def allowed_for(cls, student):
        return bool(student.branch_id) and student.branch.organization.kind in cls.KINDS

    @property
    def length(self):
        return (self.end - self.start).days + 1

    def __str__(self):
        return f'{self.student} {self.start:%d.%m}–{self.end:%d.%m}'


class Waiting(models.Model):
    """O'quv markaz: guruhsiz kutish davri (founder 2026-12-10). Guruhdan chiqarilgan o'quvchi «Kutayotganlar»ga tushadi: chiqarilgan oy
    to'liq qoladi, `start` (keyingi oyning 1-kuni) dan guruhga joylanguncha (`end`, shu kun ham) oylik yozilmaydi.
    `end` bo'sh — hali kutyapti. Yangi kelgan (hali o'qimagan) o'quvchiga yozuv kerak emas: joylanganda «kelgan sana» qo'yiladi."""
    student = models.ForeignKey('accounts.Student', on_delete=models.CASCADE, related_name='waits')
    start = models.DateField('Qaysi kundan (hisob yozilmaydi)')
    end = models.DateField('Qaysi kungacha (shu kun ham)', null=True, blank=True)
    from_group = models.CharField('Qaysi guruhdan chiqqan', max_length=60, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-start', '-id']
        verbose_name = 'Kutish davri'
        verbose_name_plural = 'Kutish davrlari'

    def covers(self, month_start, month_last):
        """Shu oy butunlay kutishda o'tganmi."""
        return self.start <= month_start and (self.end is None or self.end >= month_last)

    def __str__(self):
        return f"{self.student} {self.start:%d.%m.%Y}–{self.end:%d.%m.%Y}" if self.end else f'{self.student} {self.start:%d.%m.%Y}–'


class ReceiptCounter(models.Model):
    """Chek raqami hisoblagichi: har tashkilot va yil uchun alohida, uzluksiz (bekor qilingan chek ham raqamini saqlaydi)."""
    organization = models.ForeignKey('org.Organization', on_delete=models.CASCADE, related_name='+')
    year = models.PositiveSmallIntegerField()
    last = models.PositiveIntegerField(default=0)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['organization', 'year'], name='uniq_receipt_counter')]


def next_receipt_no(student, when=None):
    """SPS-26-00883: tashkilot kodi, chek berilgan yil (1-yanvardan 1 dan), tartib raqami.
    Bir vaqtdagi to'lovlarda raqam takrorlanmaydi — hisoblagich qatori qulflanadi."""
    org = student.branch.organization if student.branch_id else None
    year = (when or timezone.localdate()).year
    prefix = (org.receipt_prefix if org else '') or 'CH'
    if org is None:     # tashkilotsiz o'quvchi (amalda bo'lmaydi) — eski uslub
        return f'{prefix}-{year % 100:02d}-{timezone.now():%H%M%S}'
    with transaction.atomic():
        try:
            with transaction.atomic():
                ReceiptCounter.objects.get_or_create(organization=org, year=year)
        except IntegrityError:      # parallel so'rov shu paytda yaratdi
            pass
        c = ReceiptCounter.objects.select_for_update().get(organization=org, year=year)
        c.last += 1
        c.save(update_fields=['last'])
    return f'{prefix}-{year % 100:02d}-{c.last:05d}'


class Payment(models.Model):
    """Qabul qilingan to'lov. Qisman to'lov mumkin; ortiqcha summa keyingi oylar hisobiga o'tadi."""
    class Method(models.TextChoices):
        CASH = 'cash', 'Naqd'
        TERMINAL = 'terminal', "To'lov tizimi (Payme, Click...)"
        CARD = 'card', 'Plastik karta'
        TRANSFER = 'transfer', "Pul o'tkazmasi (bank)"

    student = models.ForeignKey('accounts.Student', on_delete=models.CASCADE, related_name='fee_payments')
    # Qaysi filial kassasiga tushgan (founder 2026-12-13): har filialning o'z kassasi. To'lov faqat shu filial guruhlari
    # hisobini yopadi (`services.allocate_by_branch`). Bo'sh — o'quvchining filiali.
    branch = models.ForeignKey('org.Branch', on_delete=models.PROTECT, null=True, blank=True, related_name='fee_payments',
                               verbose_name='Filial (kassa)')
    amount = models.DecimalField('Summa', max_digits=12, decimal_places=0, validators=[MinValueValidator(1)])
    method = models.CharField('Usul', max_length=10, choices=Method.choices, default=Method.CASH)
    paid_on = models.DateField('To\'lov sanasi', default=timezone.localdate)
    # Qaysi oy uchun (1-sana; founder 2026-12-10): to'lov avval shu oy hisobini, ortgani keyingi oylarni yopadi (`services.allocate`).
    # Bo'sh — eski to'lovlar: eng eski qarzdan boshlab.
    for_month = models.DateField('Qaysi oy uchun', null=True, blank=True)
    receipt_no = models.CharField('Chek raqami', max_length=20, blank=True, db_index=True)
    note = models.CharField('Izoh', max_length=200, blank=True)
    received_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    created_at = models.DateTimeField(auto_now_add=True)
    voided = models.BooleanField('Bekor qilingan', default=False)
    voided_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    voided_at = models.DateTimeField(null=True, blank=True)
    void_reason = models.CharField(max_length=200, blank=True)

    class Meta:
        ordering = ['-paid_on', '-id']
        verbose_name = "To'lov"
        verbose_name_plural = "To'lovlar"

    def save(self, *args, **kwargs):
        if self.branch_id is None:
            self.branch_id = self.student.branch_id
        if not self.receipt_no and not self.pk:
            self.receipt_no = next_receipt_no(self.student)
        super().save(*args, **kwargs)

    def __str__(self):
        return f'{self.receipt_no} {self.student} {self.amount}'
