"""O'quv markaz: kurslar, bosqichlar va narxlar (docs/markaz-bosqichlar.md). Faqat kind='center' tashkilotlar — maktab va bog'chaga tegmaydi."""
from django import forms
from django.contrib import messages
from django.db.models import Count
from django.http import Http404
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from academics.models import Course, Level
from org.scope import current_org, orgs_for

from . import audit
from .access import panel_required

CENTER = 'center'


def _center_orgs(user):
    return [o for o in orgs_for(user) if o.kind == CENTER]


def _org(request):
    orgs = _center_orgs(request.user)
    if not orgs:
        raise Http404("O'quv markaz yo'q")
    org = current_org(request)
    return (org if org.kind == CENTER else orgs[0]), orgs


def _back(org):
    return f"{reverse('panel:courses')}?org={org.pk}"


class CourseForm(forms.ModelForm):
    class Meta:
        model = Course
        fields = ['name', 'order']
        labels = {'order': 'Tartib (ro\'yxatdagi o\'rni)'}

    def __init__(self, *args, org=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.org = org

    def clean_name(self):
        name = ' '.join(self.cleaned_data['name'].split())
        if Course.objects.filter(organization=self.org, name__iexact=name).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError(f"«{name}» kursi allaqachon bor")
        return name


class LevelForm(forms.ModelForm):
    class Meta:
        model = Level
        fields = ['name', 'order', 'monthly_price', 'duration_months', 'is_active']
        labels = {'order': "Tartib (zanjirdagi o'rni: 1, 2, 3 ...)"}
        help_texts = {'monthly_price': "Hamma filialda bir xil. Guruhda o'z narxi yozilgan bo'lsa — o'sha ustun",
                      'duration_months': "Standart 3 oy; guruhda alohida o'zgartirish mumkin bo'ladi"}

    def __init__(self, *args, course=None, **kwargs):
        super().__init__(*args, **kwargs)
        self.course = course

    def clean_name(self):
        name = ' '.join(self.cleaned_data['name'].split())
        if Level.objects.filter(course=self.course, name__iexact=name).exclude(pk=self.instance.pk).exists():
            raise forms.ValidationError(f"«{name}» bosqichi shu kursda bor")
        return name

    def clean_monthly_price(self):
        v = self.cleaned_data['monthly_price']
        if v is None or v < 0:
            raise forms.ValidationError("Narx 0 yoki undan katta bo'lsin")
        return v

    def clean_duration_months(self):
        v = self.cleaned_data['duration_months']
        if not v or v > 24:
            raise forms.ValidationError('1 dan 24 oygacha')
        return v


@panel_required('payments.settings')
def courses(request):
    org, orgs = _org(request)
    items = (Course.objects.filter(organization=org)
             .prefetch_related('levels').order_by('order', 'name'))
    counts = dict(Level.objects.filter(course__organization=org).annotate(n=Count('groups')).values_list('pk', 'n'))
    data = [{'course': c, 'levels': [{'l': lv, 'n': counts.get(lv.pk, 0)} for lv in c.levels.all()]} for c in items]
    return render(request, 'panel/courses.html', {'nav': 'courses', 'org': org, 'orgs': orgs, 'items': data})


@panel_required('payments.settings')
def course_edit(request, pk=None):
    org, _ = _org(request)
    course = get_object_or_404(Course, pk=pk, organization=org) if pk else None
    form = CourseForm(request.POST or None, instance=course, org=org)
    if request.method == 'POST' and form.is_valid():
        saved = form.save(commit=False)
        saved.organization = org
        saved.save()
        audit.log(request, "Kursni o'zgartirdi" if course else "Kurs qo'shdi", saved, label=saved.name, target_type='course')
        messages.success(request, 'Saqlandi.')
        return redirect(_back(org))
    return render(request, 'panel/course_form.html', {'nav': 'courses', 'form': form, 'org': org,
                                                      'title': course.name if course else 'Yangi kurs', 'back': _back(org)})


@panel_required('payments.settings')
def level_edit(request, course_pk, pk=None):
    org, _ = _org(request)
    course = get_object_or_404(Course, pk=course_pk, organization=org)
    level = get_object_or_404(Level, pk=pk, course=course) if pk else None
    before = (int(level.monthly_price), level.duration_months, level.name) if level else None
    initial = {} if level else {'order': (course.levels.order_by('-order').values_list('order', flat=True).first() or 0) + 1,
                                'duration_months': 3, 'name': course.name if not course.levels.exists() else ''}
    form = LevelForm(request.POST or None, instance=level, course=course, initial=initial)
    if request.method == 'POST' and form.is_valid():
        saved = form.save(commit=False)
        saved.course = course
        saved.save()
        n = 0
        if level and before[0] != int(saved.monthly_price):
            # narx o'zgardi: o'z narxi yo'q guruhlarda joriy oy hisobi yangilanadi (o'tgan oylar o'zgarmaydi)
            from billing.services import recalc_current_month
            for g in saved.groups.filter(monthly_price__isnull=True):
                n += recalc_current_month(group=g)
        details = {}
        if level:
            details = audit.changes({'n': before[2], 'p': before[0], 'd': before[1]},
                                    {'n': saved.name, 'p': int(saved.monthly_price), 'd': saved.duration_months},
                                    {'n': 'nomi', 'p': 'narx', 'd': 'davomiylik (oy)'})
        audit.log(request, "Bosqichni o'zgartirdi" if level else "Bosqich qo'shdi", saved, label=str(saved),
                  target_type='level', details=details)
        messages.success(request, 'Saqlandi.' + (f' Joriy oy uchun {n} ta hisob yangilandi.' if n else ''))
        return redirect(_back(org))
    return render(request, 'panel/course_form.html', {'nav': 'courses', 'form': form, 'org': org, 'course': course,
                                                      'title': (str(level) if level else f'{course.name}: yangi bosqich'),
                                                      'back': _back(org)})
