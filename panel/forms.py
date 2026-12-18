from django import forms

from academics.models import Group
from accounts.models import Student, User
from accounts.phone import to_digits
from accounts.student_import import normalize_phone
from notices.models import Announcement
from org.scope import scope_groups

from .models import Position

DATE = forms.DateInput(attrs={'type': 'date'}, format='%Y-%m-%d')


class PhoneField(forms.CharField):
    """Telefon raqam: istalgan formatda yoziladi, '+998 90 123-45-67' ko'rinishida saqlanadi."""
    def clean(self, value):
        value = super().clean(value)
        if not value and not self.required:
            return ''
        phone = normalize_phone(value)
        if phone is None:
            raise forms.ValidationError("Telefon raqam noto'g'ri. Masalan: +998 90 123-45-67")
        return phone


def can_move_group(user, student):
    """O'quv markazda o'quvchini guruhdan-guruhga o'tkazish — faqat `students.move` ruxsati bilan (filial rahbari, founder).
    Maktab va bog'chada sinf o'zgartirish oddiy tahrir. Guruhsiz o'quvchini birinchi marta guruhga qo'shish hammaga ochiq."""
    from panel.access import perms_of
    if not student.group_id or not student.branch_id:
        return True
    from org.models import Organization
    if student.branch.organization.kind != Organization.Kind.CENTER:
        return True
    return 'students.move' in perms_of(user)


class StudentForm(forms.Form):
    last_name = forms.CharField(label='Familiya', max_length=150)
    first_name = forms.CharField(label='Ism', max_length=150)
    group = forms.ModelChoiceField(label='Sinf', queryset=Group.objects.all(), required=False, empty_label='— sinfsiz —')
    birth_date = forms.DateField(label="Tug'ilgan sana", required=False, widget=DATE)
    joined_on = forms.DateField(label="O'qishni boshlagan sana", widget=DATE, required=False,
                                help_text="Oylik hisob shu kundan: kelgan oy kunlarga bo'lib hisoblanadi, undan oldingi oylar yozilmaydi. "
                                          "Bo'sh qolsa — bugun")
    access_id = forms.CharField(label='Face ID (qurilmadagi ID)', max_length=32, required=False,
                                help_text="Bo'sh qoldirsangiz avtomatik beriladi (9001 dan). Qurilmada ID allaqachon bor bo'lsa, shuni yozing")
    # Faqat yangi o'quvchida: ota-onani shu formaning o'zida biriktirish (ixtiyoriy)
    parent_phone = PhoneField(label='Ota-ona telefoni (login)', required=False,
                              widget=forms.TextInput(attrs={'type': 'tel', 'placeholder': '+998 90 123-45-67', 'autocomplete': 'off'}))
    parent_name = forms.CharField(label='Ota-ona ism-familiyasi', max_length=150, required=False)

    def __init__(self, *args, instance=None, user=None, **kwargs):
        self.instance = instance
        if instance is not None and 'initial' not in kwargs:
            kwargs['initial'] = {'last_name': instance.user.last_name, 'first_name': instance.user.first_name,
                                 'group': instance.group, 'birth_date': instance.birth_date, 'access_id': instance.access_id,
                                 'joined_on': instance.joined_on}
        elif 'initial' not in kwargs:
            from django.utils import timezone
            kwargs['initial'] = {'joined_on': timezone.localdate()}
        super().__init__(*args, **kwargs)
        if user is not None:
            self.fields['group'].queryset = scope_groups(Group.objects.all(), user)
        if instance is not None:                 # tahrirda ota-onalar kartaning "Ota-onalar" yorlig'ida boshqariladi
            del self.fields['parent_phone'], self.fields['parent_name']
            if user is not None and not can_move_group(user, instance):
                f = self.fields['group']
                f.disabled = True
                f.help_text = "Boshqa guruhga o'tkazishni faqat filial rahbari qiladi"

    def clean(self):
        d = super().clean()
        if 'parent_phone' not in self.fields or self.errors.get('parent_phone'):
            return d
        phone, name = d.get('parent_phone'), (d.get('parent_name') or '').strip()
        if name and not phone:
            self.add_error('parent_phone', "Ota-onani biriktirish uchun telefon raqamini kiriting")
        elif phone and not name and not User.objects.filter(phone_digits=to_digits(phone)).exists():
            self.add_error('parent_name', "Bu raqam bilan hisob yo'q — ota-onaning ism-familiyasini kiriting")
        return d

    def clean_access_id(self):
        value = self.cleaned_data['access_id'].strip()
        if value:
            taken = Student.objects.filter(access_id=value)
            if self.instance is not None:
                taken = taken.exclude(pk=self.instance.pk)
            if taken.exists():
                raise forms.ValidationError(f"Bu Face ID boshqa o'quvchida: {taken.first().user.get_full_name()}")
        if not value and self.instance is not None:
            return self.instance.access_id      # tahrirda bo'sh qoldirilsa, mavjud ID saqlanadi
        return value or None


class ParentForm(forms.Form):
    name = forms.CharField(label='Ism-familiya', max_length=150)
    phone = PhoneField(label='Telefon raqam')


class StaffCreateForm(forms.Form):
    last_name = forms.CharField(label='Familiya', max_length=150)
    first_name = forms.CharField(label='Ism', max_length=150)
    phone = PhoneField(label='Telefon raqam (login)')
    position = forms.ModelChoiceField(label='Lavozim', queryset=Position.objects.all(), empty_label='— lavozimni tanlang —')


class GroupForm(forms.ModelForm):
    class Meta:
        model = Group
        fields = ['name', 'year', 'class_teacher', 'level', 'stage_started_on', 'stage_months', 'monthly_price', 'start_time', 'lesson_minutes', 'room']
        labels = {'name': 'Sinf nomi', 'year': "O'quv yili (boshlanishi)", 'monthly_price': "Oylik narx (so'm), ixtiyoriy"}
        widgets = {'start_time': forms.TimeInput(attrs={'type': 'time'}, format='%H:%M'), 'stage_started_on': DATE}
        help_texts = {'monthly_price': "Bo'sh qoldirilsa, tashkilotning umumiy oylik narxi olinadi. O'quv markazda kursga qarab alohida narx qo'yish mumkin"}

    def __init__(self, *args, branch=None, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.branch = branch or (self.instance.branch if self.instance.pk else None)
        # Bosqich — faqat o'quv markaz guruhida (maktab/bog'chada maydon yo'q, narx avvalgidek)
        org = self.branch.organization if self.branch is not None else None
        self.center = org is not None and org.kind == 'center'
        self.warnings = []
        if not self.center:
            for name in ('level', 'stage_started_on', 'stage_months', 'start_time', 'lesson_minutes', 'room'):
                del self.fields[name]
            # sinf rahbari (maktab, 18.12): shu tashkilot ustozlari
            from django.db.models import Q
            from accounts.models import User
            current = self.instance.class_teacher_id if self.instance.pk else None
            f = self.fields['class_teacher']
            f.queryset = (User.objects.filter(role=User.Role.TEACHER, is_active=True, is_demo=False)
                          .filter(Q(branches__organization=org) | Q(teachings__group__branch__organization=org) | Q(pk=current))
                          .distinct().order_by('last_name', 'first_name')) if org is not None else User.objects.none()
            f.empty_label = '— tanlanmagan —'
            f.label_from_instance = lambda u: f'{u.last_name} {u.first_name}'.strip() or u.username
        else:
            del self.fields['class_teacher']
            self._center_fields(org)
            from academics.models import Level
            qs = Level.objects.filter(course__organization=org).select_related('course')
            current = self.instance.level_id if self.instance.pk else None
            from django.db.models import Q
            qs = qs.filter(Q(is_active=True) | Q(pk=current))
            f = self.fields['level']
            f.queryset = qs
            f.empty_label = '— bosqich tanlanmagan —'
            f.label_from_instance = lambda lv: f"{lv} · {int(lv.monthly_price):,} so'm".replace(',', ' ')
            f.help_text = ("Kurs bosqichi. Narx bosqichdan olinadi (pastdagi narx bo'sh bo'lsa). Guruh bosqichni tugatgan bo'lsa, bu yerda "
                           "o'zgartirmang — «Sinflar → Bosqichlar» orqali o'tkazing: yangi narx keyingi oydan boshlanadi")
            self.fields['monthly_price'].help_text = ("Bo'sh qoldirilsa — bosqich narxi olinadi (bosqich tanlanmagan bo'lsa — tashkilot narxi). "
                                                      "Faqat shu guruhga alohida narx kerak bo'lsa yozing")
        # Filial: shu tashkilotning foydalanuvchiga ochiq filiallari orasida tanlash (guruhni boshqa filialga o'tkazish ham shu yerda)
        if user is not None and self.branch is not None:
            from org.models import Branch
            from org.scope import _base_branch_ids
            qs = Branch.objects.filter(organization_id=self.branch.organization_id, is_active=True)
            ids = _base_branch_ids(user)
            if ids is not None:
                qs = qs.filter(pk__in=set(ids) | {self.branch.pk})
            qs = qs.order_by('order', 'name')
            if qs.count() > 1:
                self.fields['branch'] = forms.ModelChoiceField(
                    label='Filial', queryset=qs, initial=self.branch, empty_label=None, required=False,
                    help_text="Boshqa filialga o'tkazilsa, shu guruhdagi o'quvchilar ham o'sha filialga o'tadi" if self.instance.pk else '')
                self.order_fields(['branch', 'name'])

    def _center_fields(self, org):
        """O'quv markaz: ustoz va dars jadvali naqshi (academics/center_schedule.py) — darslar shundan avtomatik yaratiladi."""
        from django.db.models import Q
        from academics import center_schedule as cs
        from accounts.models import User
        teaching = cs.primary_teaching(self.instance) if self.instance.pk else None
        current = teaching.teacher_id if teaching else None
        teachers = (User.objects.filter(role=User.Role.TEACHER, is_active=True)
                    .filter(Q(branches__organization=org) | Q(teachings__group__branch__organization=org) | Q(pk=current))
                    .distinct().order_by('last_name', 'first_name'))
        self.fields['teacher'] = forms.ModelChoiceField(
            label='Ustoz', queryset=teachers, required=False, initial=current, empty_label='— ustoz tanlanmagan —',
            help_text="Guruhning asosiy ustozi — darslar shu ustozga yoziladi")
        self.fields['teacher'].label_from_instance = lambda u: f'{u.last_name} {u.first_name}'.strip() or u.username
        self.fields['days'] = forms.ChoiceField(label='Dars kunlari', choices=cs.PATTERN_CHOICES, required=False,
                                                initial=cs.pattern_of(self.instance.weekdays))
        self.fields['custom_days'] = forms.MultipleChoiceField(
            label='Kunlar («Boshqa kunlar» tanlansa)', required=False, widget=forms.CheckboxSelectMultiple,
            choices=[(str(i), d) for i, d in enumerate(cs.DAY_SHORT)], initial=[str(d) for d in cs.days_of(self.instance.weekdays)])
        self.fields['start_time'].label = 'Dars boshlanishi'
        self.fields['lesson_minutes'] = forms.TypedChoiceField(label='Dars davomiyligi', coerce=int, choices=cs.MINUTES_CHOICES,
                                                               required=False, empty_value=None,
                                                               initial=self.instance.lesson_minutes or cs.DEFAULT_MINUTES)
        from academics import rooms
        names = rooms.names_for(self.branch.pk if self.branch else None)
        if names:
            self.fields['room'] = rooms.choice_field(names, self.instance.room or '', 'Xona (ixtiyoriy)')
            self.fields['room'].help_text = ("Hamma dars kunlari uchun. Alohida kunga boshqa xona — «Dars jadvali»da o'sha darsni bosing. "
                                             "Xonalar ro'yxati — «Dars jadvali → Xonalar»")
        else:
            self.fields['room'].label = 'Xona (ixtiyoriy)'
            self.fields['room'].help_text = "Filial xonalari ro'yxatini «Dars jadvali → Xonalar» bo'limida tuzing — keyin ro'yxatdan tanlanadi"
        self.order_fields(['branch', 'name', 'year', 'level', 'stage_started_on', 'stage_months', 'monthly_price', 'teacher', 'days', 'custom_days',
                           'start_time', 'lesson_minutes', 'room'])

    def _clean_center(self, data):
        from academics import center_schedule as cs
        pattern = data.get('days') or ''
        weekdays = cs.PATTERNS.get(pattern, '')
        if pattern == 'custom':
            weekdays = ''.join(sorted(set(data.get('custom_days') or [])))
            if not weekdays:
                self.add_error('custom_days', 'Kamida bitta kunni belgilang')
        if weekdays and not data.get('start_time'):
            self.add_error('start_time', 'Dars boshlanish vaqtini kiriting')
        if not weekdays and data.get('start_time'):
            self.add_error('days', 'Dars kunlarini tanlang')
        self.instance.weekdays = weekdays
        if weekdays and not data.get('lesson_minutes'):
            data['lesson_minutes'] = cs.DEFAULT_MINUTES
        teacher = data.get('teacher')
        if teacher and not (self.instance.pk and cs.primary_teaching(self.instance)) and not data.get('level'):
            self.add_error('level', "Ustoz biriktirish uchun bosqichni tanlang (fan bosqich kursidan olinadi)")
        if self.errors:
            return
        busy_teacher, busy_room = cs.clashes(self.instance if self.instance.pk else Group(branch=self.branch), weekdays,
                                             data.get('start_time'), data.get('lesson_minutes'), data.get('room'), teacher)
        if busy_teacher:
            self.add_error('teacher', 'Ustozda shu vaqtda boshqa dars bor: ' + '; '.join(busy_teacher[:3]))
        if busy_room:
            self.warnings.append('Xona shu vaqtda band: ' + '; '.join(busy_room[:3]))

    def clean(self):
        data = super().clean()
        if self.center:
            self._clean_center(data)
        if data.get('branch'):
            self.branch = data['branch']
            if 'name' in data:              # nom yangi filialda band emasligini qayta tekshirish
                try:
                    self.clean_name_in_branch(data['name'])
                except forms.ValidationError as e:
                    self.add_error('name', e)
        return data

    def clean_name(self):
        return self.clean_name_in_branch(self.cleaned_data['name'])

    def clean_name_in_branch(self, name):
        name = ' '.join(name.split())
        clash = Group.objects.filter(branch=self.branch, name__iexact=name).exclude(pk=self.instance.pk)
        if self.branch is not None and clash.exists():
            raise forms.ValidationError(f"«{name}» nomi shu filialda allaqachon bor")
        return name

    def clean_monthly_price(self):
        value = self.cleaned_data.get('monthly_price')
        if value is not None and value < 0:
            raise forms.ValidationError("Narx manfiy bo'lishi mumkin emas")
        return value or None


class AnnouncementForm(forms.ModelForm):
    class Meta:
        model = Announcement
        fields = ['title', 'body', 'audience', 'group']
        labels = {'title': 'Sarlavha', 'body': 'Matn', 'audience': 'Kimlar uchun', 'group': 'Sinf (ixtiyoriy)'}
        help_texts = {'group': "Bo'sh qoldirilsa, barcha sinflarga ko'rinadi"}

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['group'].empty_label = '— hamma sinflar —'
        if user is not None:
            self.fields['group'].queryset = scope_groups(Group.objects.all(), user)


class PositionForm(forms.Form):
    name = forms.CharField(label='Lavozim nomi', max_length=60)
    is_owner = forms.BooleanField(label="To'liq ruxsat (maktab egasi)", required=False)


class ImportForm(forms.Form):
    group = forms.CharField(label='Sinf nomi', max_length=50, required=False,
                            help_text="Bo'sh qoldirilsa, fayl nomidan olinadi (masalan: '10-sinf o'quvchilari.xlsx' → 10-Sinf)")
    file = forms.FileField(label='Excel fayl (.xlsx)')

    def clean_file(self):
        f = self.cleaned_data['file']
        if not f.name.lower().endswith('.xlsx'):
            raise forms.ValidationError('Faqat .xlsx fayl')
        if f.size > 3 * 1024 * 1024:
            raise forms.ValidationError('Fayl 3 MB dan katta bo\'lmasin')
        return f
