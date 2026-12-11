from datetime import timedelta

from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.utils import timezone

WEEKDAYS = [(0, 'Du'), (1, 'Se'), (2, 'Ch'), (3, 'Pa'), (4, 'Ju'), (5, 'Sh'), (6, 'Ya')]


class Dish(models.Model):
    """Taom. Rasmi bir marta yuklanadi va menyuning hamma kunlarida, har siklda qayta ishlatiladi (oshpaz platformaga kirmaydi).
    Bitta taom bir nechta tashkilotda ishlatilishi mumkin (non, choy, osh...), shuning uchun umumiy."""
    name = models.CharField('Nomi', max_length=120, unique=True)
    photo = models.ImageField('Rasmi', upload_to='dishes/', blank=True, null=True)

    class Meta:
        ordering = ['name']
        verbose_name = 'Taom'
        verbose_name_plural = 'Taomlar'

    def __str__(self):
        return self.name


class MealPlan(models.Model):
    """Tashkilotning taomnoma sozlamasi: sikl uzunligi (14 kun), qaysi kunlari ovqat beriladi va sikl qaysi kundan boshlangani.
    Sikl faqat ovqat beriladigan kunlar bo'yicha ketadi: dam olish, bayram va ta'til kunlarida to'xtab turadi."""
    organization = models.OneToOneField('org.Organization', on_delete=models.CASCADE, related_name='meal_plan', verbose_name='Tashkilot')
    cycle_length = models.PositiveSmallIntegerField('Sikl uzunligi (kun)', default=14, validators=[MinValueValidator(1), MaxValueValidator(31)])
    weekdays = models.CharField('Ovqat beriladigan hafta kunlari', max_length=20, default='0,1,2,3,4,5')
    anchor_date = models.DateField('Sikl hisobi boshlangan sana', default=timezone.localdate)
    anchor_day = models.PositiveSmallIntegerField('Shu sanadagi sikl kuni', default=1, validators=[MinValueValidator(1)])
    monthly = models.BooleanField("Har oy 1-kundan boshlanadi", default=False,
                                  help_text="Oyning birinchi ovqatli kuni — 1-kun (bog'cha). O'chirilgan bo'lsa sikl uzluksiz ketadi")
    weekly = models.BooleanField("Hafta kunlariga bog'langan", default=False,
                                 help_text="1-haftaning dushanbasi — 1-kun, seshanbasi — 2-kun... (sanoq sikl boshlangan sanadagi haftadan). "
                                           "Bayram kuni o'sha kun menyusi tushib qoladi, keyingi kunlar surilmaydi")
    extra_date = models.DateField('Alohida sana', null=True, blank=True,
                                  help_text="Shu sanada (bayram bo'lsa ham) quyidagi kun menyusi ko'rinadi; oddiy sanoq o'zgarmaydi")
    extra_day = models.PositiveSmallIntegerField('Alohida sanadagi sikl kuni', null=True, blank=True)

    class Meta:
        verbose_name = 'Taomnoma sozlamasi'
        verbose_name_plural = 'Taomnoma sozlamalari'

    @property
    def days(self):
        return {int(x) for x in self.weekdays.split(',') if x.strip().isdigit()}

    def _off_days(self, start, end):
        """Davrga tushadigan ovqatsiz kunlar va tashkilotning dam olish kunlari (org.Holiday)."""
        from org.models import Holiday
        return [h for model in (NoMealDay, Holiday)
                for h in model.objects.filter(organization_id=self.organization_id, start__lte=end, end__gte=start)]

    def is_served_day(self, d):
        if d.weekday() not in self.days:
            return False
        return not self._off_days(d, d)

    def cycle_day(self, d):
        """Berilgan sana sikldagi nechanchi kun (1..cycle_length); ovqat berilmaydigan kun yoki hisob boshidan oldingi sana bo'lsa None."""
        return self.cycle_days(d, d).get(d)

    def week_start(self):
        return self.anchor_date - timedelta(days=self.anchor_date.weekday())

    def _weekly_days(self, first, last):
        """Hafta kunlariga bog'langan sikl: sana -> (haftalar soni × ovqatli kunlar soni + hafta ichidagi o'rni) % sikl + 1."""
        order, start = sorted(self.days), self.week_start()
        off, out, cur = self._off_days(first, last), {}, first
        while cur <= last:
            if cur.weekday() in order and not any(h.start <= cur <= h.end for h in off):
                weeks = (cur - start).days // 7
                out[cur] = (weeks * len(order) + order.index(cur.weekday())) % self.cycle_length + 1
            cur += timedelta(days=1)
        return out

    def cycle_days(self, first, last):
        """Davrdagi ovqatli kunlar: {sana: sikl kuni}. `monthly` bo'lsa hisob har oyning 1-sanasidan qayta boshlanadi,
        `weekly` bo'lsa har kun hafta kuniga bog'langan (bayram sanoqni surmaydi)."""
        if self.weekly:
            out = self._weekly_days(first, last)
            if self.extra_date and self.extra_day and first <= self.extra_date <= last:
                out[self.extra_date] = self.extra_day
            return out
        cur, count = (first.replace(day=1), 0) if self.monthly else (self.anchor_date, self.anchor_day - 1)
        days, off, out = self.days, self._off_days(cur, last), {}
        while cur <= last:
            if self.monthly and cur.day == 1:
                count = 0
            if cur.weekday() in days and not any(h.start <= cur <= h.end for h in off):
                if cur >= first:
                    out[cur] = count % self.cycle_length + 1
                count += 1
            cur += timedelta(days=1)
        if self.extra_date and self.extra_day and first <= self.extra_date <= last:
            out[self.extra_date] = self.extra_day      # bir martalik ko'rsatish: sanoqqa kirmaydi
        return out

    def set_today(self, day, today=None):
        """«Bugun sikldagi N-kun» deb belgilash: hisob shu sanadan boshlanadi.
        `weekly` bo'lsa faqat hafta tanlanadi: N qaysi haftaga tushsa, bugungi hafta o'sha hafta bo'ladi."""
        today, day = today or timezone.localdate(), min(max(day, 1), self.cycle_length)
        if self.weekly:
            week = (day - 1) // max(len(self.days), 1)
            self.anchor_date, self.anchor_day = today - timedelta(days=today.weekday() + 7 * week), 1
            return
        self.anchor_date, self.anchor_day = today, day

    def set_weekdays(self, new_days, today=None):
        """Ovqat beriladigan kunlar o'zgarganda (masalan dekabrdan shanba qo'shilsa) sikl hisobi buzilmasligi uchun
        avval bugungi sikl kunini eski sozlama bo'yicha aniqlab, hisobni bugundan qayta boshlaymiz."""
        today = today or timezone.localdate()
        if self.weekly:     # hafta kuniga bog'langan: hisob haftadan, kunlar ro'yxatini almashtirish kifoya
            self.weekdays = ','.join(str(d) for d in sorted(new_days))
            return
        current = self.cycle_day(today)
        if current is None:     # bugun ovqat berilmaydi: keyingi ovqat beriladigan kun uchun hisoblaymiz
            probe = today
            for _ in range(14):
                probe += timedelta(days=1)
                current = self.cycle_day(probe)
                if current is not None:
                    break
            today = probe if current is not None else today
        self.weekdays = ','.join(str(d) for d in sorted(new_days))
        if current is not None:
            self.anchor_date, self.anchor_day = today, current

    def __str__(self):
        return f'{self.organization} — {self.cycle_length} kunlik sikl'


class MealType(models.Model):
    """Ovqat turi (tushlik, ikkinchi tushlik/poldnik, nonushta...). Tashkilot o'zi qaysilari borligini belgilaydi."""
    organization = models.ForeignKey('org.Organization', on_delete=models.CASCADE, related_name='meal_types', verbose_name='Tashkilot')
    name = models.CharField('Nomi', max_length=60)
    order = models.PositiveSmallIntegerField('Tartib', default=0)
    is_active = models.BooleanField('Faol', default=True)
    at = models.TimeField('Soat', null=True, blank=True, help_text="Ota-onaga dars jadvalida shu vaqtda ko'rinadi. Bo'sh bo'lsa: 1-tur 12:30, 2-tur 15:30.")

    class Meta:
        ordering = ['order', 'id']
        constraints = [models.UniqueConstraint(fields=['organization', 'name'], name='uniq_mealtype_per_org')]
        verbose_name = 'Ovqat turi'
        verbose_name_plural = 'Ovqat turlari'

    def __str__(self):
        return self.name

    def start_time(self):
        """Ovqat vaqti: kiritilgan bo'lsa shu, bo'lmasa tartibiga qarab standart (tushlik 12:30, poldnik 15:30, keyingilari 30 daqiqadan)."""
        if self.at:
            return self.at
        from datetime import time
        defaults = [time(12, 30), time(15, 30)]
        return defaults[self.order - 1] if 1 <= self.order <= len(defaults) else time(16, 0)


class MenuEntry(models.Model):
    """Sikldagi bir kun, bir ovqat turi uchun taomlar. `not_served` — o'sha kuni bu ovqat «ko'zda tutilmagan» (masalan poldnik yo'q)."""
    organization = models.ForeignKey('org.Organization', on_delete=models.CASCADE, related_name='menu_entries')
    cycle_day = models.PositiveSmallIntegerField('Sikl kuni')
    meal_type = models.ForeignKey(MealType, on_delete=models.CASCADE, related_name='entries')
    dishes = models.ManyToManyField(Dish, through='MenuDish', related_name='entries')
    not_served = models.BooleanField("Ko'zda tutilmagan", default=False)

    class Meta:
        ordering = ['cycle_day', 'meal_type__order']
        constraints = [models.UniqueConstraint(fields=['organization', 'cycle_day', 'meal_type'], name='uniq_menu_entry')]
        verbose_name = 'Menyu yozuvi'
        verbose_name_plural = 'Menyu yozuvlari'

    def ordered_dishes(self):
        return [md.dish for md in self.items.select_related('dish').order_by('order', 'id')]

    def __str__(self):
        return f'{self.cycle_day}-kun · {self.meal_type}'


class MenuDish(models.Model):
    entry = models.ForeignKey(MenuEntry, on_delete=models.CASCADE, related_name='items')
    dish = models.ForeignKey(Dish, on_delete=models.PROTECT, related_name='menu_items')
    order = models.PositiveSmallIntegerField(default=0)

    class Meta:
        ordering = ['order', 'id']
        constraints = [models.UniqueConstraint(fields=['entry', 'dish'], name='uniq_menu_dish')]


class MenuDay(models.Model):
    """Sikl kunining umumiy rasmi (bog'cha: bir kunlik ovqatlar solingan patnis). Ota-onaning «Menyu» bo'limida chiqadi."""
    organization = models.ForeignKey('org.Organization', on_delete=models.CASCADE, related_name='menu_days')
    cycle_day = models.PositiveSmallIntegerField('Sikl kuni')
    photo = models.ImageField('Rasmi', upload_to='menu/')
    is_poster = models.BooleanField("Tayyor afisha (matni rasmning o'zida)", default=False)

    class Meta:
        constraints = [models.UniqueConstraint(fields=['organization', 'cycle_day'], name='uniq_menu_day')]
        verbose_name = 'Menyu kuni rasmi'
        verbose_name_plural = 'Menyu kunlari rasmlari'

    def __str__(self):
        return f'{self.organization} · {self.cycle_day}-kun'


class NoMealDay(models.Model):
    """Ovqat berilmaydigan kunlar (bayram, ta'til): bu kunlarda sikl to'xtab turadi."""
    organization = models.ForeignKey('org.Organization', on_delete=models.CASCADE, related_name='no_meal_days')
    start = models.DateField('Boshlanishi')
    end = models.DateField('Tugashi')
    reason = models.CharField('Sabab', max_length=100, blank=True)

    class Meta:
        ordering = ['-start']
        verbose_name = "Ovqatsiz kun (ta'til)"
        verbose_name_plural = "Ovqatsiz kunlar (ta'til)"

    def __str__(self):
        return f'{self.start:%d.%m.%Y}–{self.end:%d.%m.%Y} {self.reason}'
