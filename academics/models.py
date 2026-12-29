from django.conf import settings
from django.db import models


class Group(models.Model):
    name = models.CharField('Guruh nomi', max_length=50)
    year = models.PositiveSmallIntegerField('O\'quv yili (boshlanishi)', default=2026)
    branch = models.ForeignKey('org.Branch', on_delete=models.PROTECT, null=True, blank=True, related_name='groups',
                               verbose_name='Filial')
    monthly_price = models.DecimalField("Oylik narx (so'm)", max_digits=12, decimal_places=0, null=True, blank=True,
                                        help_text="Bo'sh qoldirilsa, tashkilotning umumiy oylik narxi olinadi. Masalan o'quv markazda kursga qarab")
    # Faqat o'quv markaz: guruh qaysi kurs bosqichida (narx bosqichdan; docs/markaz-bosqichlar.md). Maktab/bog'chada bo'sh.
    level = models.ForeignKey('academics.Level', on_delete=models.PROTECT, null=True, blank=True, related_name='groups',
                              verbose_name='Bosqich')
    # Faqat o'quv markaz: dars jadvali naqshi — shundan `Lesson` lar avtomatik yaratiladi (academics/center_schedule.py)
    class_teacher = models.ForeignKey('accounts.User', on_delete=models.SET_NULL, null=True, blank=True, related_name='homeroom_groups',
                                      verbose_name='Sinf rahbari', help_text="Maktab: sinfga biriktirilgan ustoz — «Mening sinfim» sahifasini va o'quvchilar telefonlarini ko'radi")
    weekdays = models.CharField('Dars kunlari', max_length=7, blank=True, help_text="Hafta kunlari raqamlari: 0=Du … 5=Sha, masalan «024»")
    start_time = models.TimeField('Dars boshlanishi', null=True, blank=True)
    lesson_minutes = models.PositiveSmallIntegerField('Dars davomiyligi (daqiqa)', null=True, blank=True)
    room = models.CharField('Xona', max_length=30, blank=True)
    # Faqat o'quv markaz: hozirgi bosqich muddati (academics/stages.py)
    stage_started_on = models.DateField('Bosqich boshlangan sana', null=True, blank=True)
    stage_months = models.PositiveSmallIntegerField('Bosqich davomiyligi (oy)', null=True, blank=True,
                                                    help_text="Bo'sh qoldirilsa — bosqichniki (odatda 3 oy)")

    class Meta:
        verbose_name = 'Guruh'
        verbose_name_plural = 'Guruhlar'
        ordering = ['name']
        # nom filial ichida noyob: turli tashkilotda bir xil «7-A» bo'lishi mumkin
        constraints = [models.UniqueConstraint(fields=['branch', 'name'], name='uniq_group_name_per_branch')]

    def save(self, *args, **kwargs):
        if self.branch_id is None:
            from org.models import default_branch
            self.branch = default_branch()
        super().save(*args, **kwargs)

    def __str__(self):
        return self.name

    @property
    def schedule_label(self):
        """O'quv markaz guruhi jadvali: «Toq kunlar · 14:00–15:30 · 12-xona» (bo'lmasa '')."""
        from .center_schedule import schedule_label
        return schedule_label(self)


class Subject(models.Model):
    name = models.CharField('Fan nomi', max_length=100, unique=True)

    class Meta:
        verbose_name = 'Fan'
        verbose_name_plural = 'Fanlar'
        ordering = ['name']

    def __str__(self):
        return self.name


class Teaching(models.Model):
    """Ustoz + fan + guruh bog'lanishi (kim kimga qaysi fanni o'qitadi)."""
    teacher = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True,
                                related_name='teachings', limit_choices_to={'role': 'teacher'},
                                verbose_name='Ustoz')
    subject = models.ForeignKey(Subject, on_delete=models.CASCADE, related_name='teachings', verbose_name='Fan')
    group = models.ForeignKey(Group, on_delete=models.CASCADE, related_name='teachings', verbose_name='Guruh')

    class Meta:
        verbose_name = 'Dars biriktirish'
        verbose_name_plural = 'Darslar biriktirish'
        unique_together = ('teacher', 'subject', 'group')

    def __str__(self):
        return f'{self.subject} — {self.group} ({self.teacher or "ustozsiz"})'


class Lesson(models.Model):
    class Weekday(models.IntegerChoices):
        MON = 0, 'Dushanba'
        TUE = 1, 'Seshanba'
        WED = 2, 'Chorshanba'
        THU = 3, 'Payshanba'
        FRI = 4, 'Juma'
        SAT = 5, 'Shanba'

    teaching = models.ForeignKey(Teaching, on_delete=models.CASCADE, related_name='lessons', verbose_name='Dars')
    weekday = models.PositiveSmallIntegerField('Hafta kuni', choices=Weekday.choices)
    period = models.PositiveSmallIntegerField('Dars soati (1-8)', default=1)
    start = models.TimeField('Boshlanishi')
    end = models.TimeField('Tugashi')
    room = models.CharField('Xona', max_length=30, blank=True)
    # Jadval yangilanganda eski darslar o'chirilmaydi (davomat tarixi saqlansin), faqat yashiriladi
    active = models.BooleanField('Faol', default=True)
    # Dars jadvalda qaysi kunlardan qaysi kungacha bo'lgan («davomat olinmagan» nazorati o'tgan kunlar uchun shundan foydalanadi).
    # Bo'sh valid_from — noma'lum (eski yozuv), har doim bor deb olinadi; nofaol darsda bo'sh valid_to — qachon chiqqani noma'lum.
    valid_from = models.DateField('Jadvalga kirgan sana', null=True, blank=True)
    valid_to = models.DateField('Jadvaldan chiqqan sana', null=True, blank=True)

    class Meta:
        verbose_name = 'Dars jadvali'
        verbose_name_plural = 'Dars jadvali'
        ordering = ['weekday', 'period', 'start']

    def __str__(self):
        return f'{self.get_weekday_display()} {self.period}-soat — {self.teaching}'

    def save(self, *args, **kwargs):
        if self._state.adding and self.valid_from is None:
            from django.utils import timezone
            self.valid_from = timezone.localdate()
        super().save(*args, **kwargs)

    @staticmethod
    def retire_fields():
        """Darsni jadvaldan chiqarishda yoziladigan maydonlar: bugundan boshlab yo'q (oxirgi kuni — kecha)."""
        from datetime import timedelta
        from django.utils import timezone
        return {'active': False, 'valid_to': timezone.localdate() - timedelta(days=1)}

    @staticmethod
    def on_date_q(day):
        """Shu kuni jadvalda bo'lgan darslar sharti (hafta kunisiz)."""
        started = models.Q(valid_from__isnull=True) | models.Q(valid_from__lte=day)
        current = models.Q(active=True) & (models.Q(valid_to__isnull=True) | models.Q(valid_to__gte=day))
        retired = models.Q(active=False, valid_to__gte=day)
        return started & (current | retired)


class Enrollment(models.Model):
    """O'quvchining QO'SHIMCHA guruhi (o'quv markazda bir o'quvchi bir nechta kursda: ingliz tili + matematika).

    Asosiy guruh — `Student.group` (maktabda sinf); bu yerda faqat qo'shimchalari. Har yozilishning o'z oylik hisobi
    (guruh narxi bo'yicha), jadvali, jurnali bor. Chiqqanda `left_on` qo'yiladi — tarix saqlanadi."""
    student = models.ForeignKey('accounts.Student', on_delete=models.CASCADE, related_name='enrollments', verbose_name="O'quvchi")
    group = models.ForeignKey(Group, on_delete=models.CASCADE, related_name='enrollments', verbose_name='Guruh')
    joined_on = models.DateField("Qo'shilgan sana", null=True, blank=True)
    left_on = models.DateField('Chiqqan sana', null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = "Qo'shimcha guruh"
        verbose_name_plural = "Qo'shimcha guruhlar"
        constraints = [models.UniqueConstraint(fields=['student', 'group'], name='uniq_enrollment')]

    def __str__(self):
        return f'{self.student} — {self.group}'

    @property
    def active(self):
        return self.left_on is None

    @classmethod
    def allowed_for(cls, student):
        """Maktabda qo'shimcha guruh yo'q (foydalanuvchi, 2026-12-29): o'quvchi bitta sinfda, sinf «Tahrirlash»da almashtiriladi."""
        return bool(student.branch_id) and student.branch.organization.kind != 'school'


# ---------------------------------------------------------------- o'quv markaz: kurslar va bosqichlar (docs/markaz-bosqichlar.md)

class Course(models.Model):
    """O'quv markaz kursi: Ingliz tili (bosqichlar zanjiri), CEFR, Junior, Matematika ... Faqat kind='center' tashkilotda."""
    organization = models.ForeignKey('org.Organization', on_delete=models.CASCADE, related_name='courses', verbose_name='Tashkilot')
    name = models.CharField('Kurs nomi', max_length=60)
    order = models.PositiveSmallIntegerField('Tartib', default=0)

    class Meta:
        verbose_name = 'Kurs'
        verbose_name_plural = 'Kurslar'
        ordering = ['order', 'name']
        constraints = [models.UniqueConstraint(fields=['organization', 'name'], name='uniq_course_name_per_org')]

    def __str__(self):
        return self.name


class Level(models.Model):
    """Kurs bosqichi: tartib bo'yicha zanjir (Beginner → Elementary → ...). Narx hamma filialda bir xil (founder, 2026-12-03)."""
    course = models.ForeignKey(Course, on_delete=models.CASCADE, related_name='levels', verbose_name='Kurs')
    name = models.CharField('Bosqich nomi', max_length=60)
    order = models.PositiveSmallIntegerField('Tartib', default=0)
    monthly_price = models.DecimalField("Oylik narx (so'm)", max_digits=12, decimal_places=0)
    duration_months = models.PositiveSmallIntegerField('Davomiyligi (oy)', default=3)
    is_active = models.BooleanField('Faol', default=True, help_text="Nofaol bosqich yangi guruhga tanlanmaydi (eski guruhlarda qoladi)")

    class Meta:
        verbose_name = 'Bosqich'
        verbose_name_plural = 'Bosqichlar'
        ordering = ['course__order', 'course__name', 'order', 'pk']
        constraints = [models.UniqueConstraint(fields=['course', 'name'], name='uniq_level_name_per_course')]

    def __str__(self):
        return self.name if self.name == self.course.name else f'{self.course.name} — {self.name}'

    def next_level(self):
        """Zanjirdagi keyingi faol bosqich; oxirgisi bo'lsa None (masalan IELTS Max — kurs tugaydi)."""
        return self.course.levels.filter(is_active=True, order__gt=self.order).order_by('order', 'pk').first()


class StageFinish(models.Model):
    """Guruh bosqichini yakunlash: ustoz natijalarni belgilaydi → rahbar tasdiqlaydi (academics/stages.py).
    Tasdiqlangani — guruhning bosqichlar tarixi; `price_from` oyigacha hisob `old_price` bo'yicha (billing.services.group_price)."""
    class Status(models.TextChoices):
        DRAFT = 'draft', "Ustoz to'ldiryapti"
        SENT = 'sent', 'Tasdiqlash kutilmoqda'
        APPROVED = 'approved', 'Tasdiqlangan'

    class After(models.TextChoices):
        NEXT = 'next', "Keyingi bosqichga o'tadi"
        SAME = 'same', 'Shu bosqichda davom etadi'
        FINISH = 'finish', 'Kurs tugadi'

    group = models.ForeignKey(Group, on_delete=models.CASCADE, related_name='stage_finishes', verbose_name='Guruh')
    level = models.ForeignKey(Level, on_delete=models.PROTECT, related_name='+', verbose_name='Yakunlangan bosqich')
    group_name = models.CharField('Guruh nomi (yakunlangan paytda)', max_length=50, blank=True)
    started_on = models.DateField('Bosqich boshlangan', null=True, blank=True)
    status = models.CharField('Holat', max_length=10, choices=Status.choices, default=Status.DRAFT)
    note = models.CharField('Izoh (qaytarish sababi)', max_length=300, blank=True)
    sent_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    sent_at = models.DateTimeField(null=True, blank=True)
    approved_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, blank=True, related_name='+')
    approved_at = models.DateTimeField(null=True, blank=True)
    after = models.CharField('Guruh keyin', max_length=10, choices=After.choices, blank=True)
    next_level = models.ForeignKey(Level, on_delete=models.PROTECT, null=True, blank=True, related_name='+', verbose_name='Keyingi bosqich')
    old_price = models.DecimalField('Oldingi oylik narx', max_digits=12, decimal_places=0, null=True, blank=True)
    price_from = models.DateField('Yangi narx qaysi oydan', null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name = 'Bosqichni yakunlash'
        verbose_name_plural = 'Bosqichni yakunlashlar'
        ordering = ['-pk']
        constraints = [models.UniqueConstraint(fields=['group'], condition=~models.Q(status='approved'), name='uniq_open_stage_finish')]

    def __str__(self):
        return f'{self.group_name or self.group}: {self.level}'


class StageResult(models.Model):
    """O'quvchining bosqich natijasi (tasdiqlangach — uning bosqichlar tarixi)."""
    class Result(models.TextChoices):
        PASSED = 'passed', "O'tdi"
        REPEAT = 'repeat', "Qayta o'qiydi"
        LEFT = 'left', 'Ketdi'

    finish = models.ForeignKey(StageFinish, on_delete=models.CASCADE, related_name='results')
    student = models.ForeignKey('accounts.Student', on_delete=models.CASCADE, related_name='stage_results', verbose_name="O'quvchi")
    result = models.CharField('Natija', max_length=10, choices=Result.choices, blank=True)
    score = models.DecimalField('Ball', max_digits=5, decimal_places=1, null=True, blank=True)
    # «Qayta o'qiydi»: qaysi guruhga; ikkalasi ham bo'sh — hali tanlanmagan
    target = models.ForeignKey(Group, on_delete=models.SET_NULL, null=True, blank=True, related_name='+', verbose_name="Qayta o'qiydigan guruh")
    target_new = models.BooleanField('Yangi ochiladigan guruhga', default=False)

    class Meta:
        verbose_name = "O'quvchining bosqich natijasi"
        verbose_name_plural = "O'quvchilarning bosqich natijalari"
        constraints = [models.UniqueConstraint(fields=['finish', 'student'], name='uniq_stage_result')]

    def __str__(self):
        return f'{self.student}: {self.get_result_display() or "—"}'


class Room(models.Model):
    """Filial xonasi: raqam («8») yoki nom («Oxford»). Guruh va darsda shu ro'yxatdan tanlanadi; `Group.room` / `Lesson.room` da
    xona nomi matn sifatida saqlanadi (2026-12-06)."""
    branch = models.ForeignKey('org.Branch', on_delete=models.CASCADE, related_name='rooms', verbose_name='Filial')
    name = models.CharField('Xona raqami yoki nomi', max_length=30)
    order = models.PositiveSmallIntegerField('Tartib', default=0)
    is_active = models.BooleanField('Faol', default=True)

    class Meta:
        ordering = ['branch', 'order', 'name']
        constraints = [models.UniqueConstraint(fields=['branch', 'name'], name='uniq_room_per_branch')]
        verbose_name = 'Xona'
        verbose_name_plural = 'Xonalar'

    def __str__(self):
        from .rooms import label
        return label(self.name)
