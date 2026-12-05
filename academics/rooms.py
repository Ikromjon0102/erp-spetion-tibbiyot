"""Filial xonalari (2026-12-06): ro'yxat, ko'rsatish («8» → «8-xona»), formadagi tanlov."""
import re

from django import forms

_NUM = re.compile(r'^\s*(\d+)\s*(?:-?\s*xona)?\s*$', re.IGNORECASE)


def normalize(raw):
    """«8-xona», «8 xona», « 8 » → «8»; nomlar («Oxford», «Kichik zal») o'zgarmaydi."""
    raw = ' '.join((raw or '').split())
    m = _NUM.match(raw)
    return m.group(1) if m else raw


def label(name):
    """Ekranda: raqam — «8-xona», nom — o'zicha."""
    name = (name or '').strip()
    if not name:
        return ''
    return f'{name}-xona' if name.isdigit() else name


def names_for(branch_id):
    from .models import Room
    if not branch_id:
        return []
    return list(Room.objects.filter(branch_id=branch_id, is_active=True).order_by('order', 'name').values_list('name', flat=True))


def _sort_key(name):
    return (0, int(name), '') if name.isdigit() else (1, 0, name.lower())


def choice_field(names, current='', label_text='Xona'):
    """Xona tanlovi (ro'yxatda yo'q eski qiymat ham ko'rinadi, o'chib ketmasin)."""
    names = sorted(set(names), key=_sort_key)
    if current and current not in names:
        names.append(current)
    return forms.ChoiceField(label=label_text, required=False, initial=current,
                             choices=[('', '— xona tanlanmagan —')] + [(n, label(n)) for n in names],
                             help_text="Ro'yxat — «Dars jadvali → Xonalar» bo'limida")


def busy(branch_id, weekday, start, end, room, exclude_lesson=None, exclude_group=None):
    """Shu filialda shu vaqtda shu xonadagi boshqa dars (yoki None)."""
    from .models import Lesson
    if not room or not branch_id:
        return None
    qs = Lesson.objects.filter(active=True, weekday=weekday, start__lt=end, end__gt=start, room__iexact=room.strip(),
                               teaching__group__branch_id=branch_id).select_related('teaching__group')
    if exclude_lesson is not None:
        qs = qs.exclude(pk=exclude_lesson)
    if exclude_group is not None:
        qs = qs.exclude(teaching__group_id=exclude_group)
    return qs.first()
