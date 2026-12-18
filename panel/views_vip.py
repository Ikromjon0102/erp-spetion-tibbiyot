"""VIP: founder va oilasi — yuzi hamma tashkilotlarning hamma terminalida (2026-12-18).

VIP — `User.Role.VIP` hisobi: tizimga kira olmaydi (paroli yo'q), filialga bog'lanmaydi, o'quvchi/ustoz/xodim ro'yxatlarida, davomatda
va maoshda ko'rinmaydi. Face ID 6xxx oralig'idan. Rasm yuklanganda gateway'dagi hamma terminalga navbat orqali yuboriladi
(`access.sync.eligible_users` VIP'ni har bir terminalga qo'shadi); o'chirilganda hamma terminaldan olib tashlanadi.
Faqat rahbariyat (barcha filiallarni ko'radigan hisob) boshqaradi."""
import secrets

from django import forms
from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from access import face_queue
from access.face_status import statuses
from access.models import Device
from accounts.face_ids import next_vip_id
from accounts.models import User
from accounts.photos import PhotoError, save_photo
from org.scope import branch_ids

from . import audit
from .access import panel_required


class VipForm(forms.Form):
    first_name = forms.CharField(label='Ism', max_length=150)
    last_name = forms.CharField(label='Familiya', max_length=150, required=False)
    photo = forms.ImageField(label='Yuz rasmi', required=False,
                             help_text="Yuz to'g'ridan, yorug' joyda, ko'zoynaksiz. Terminalda shu ism ko'rinadi.")


def _owner_only(request):
    if branch_ids(request.user) is not None:
        raise PermissionDenied


def _all_branches():
    return set(Device.objects.filter(is_active=True).exclude(branch__isnull=True).values_list('branch_id', flat=True))


def _vip(pk):
    return get_object_or_404(User, pk=pk, role=User.Role.VIP)


def _apply_photo(request, user, upload):
    try:
        save_photo(user, upload)
    except PhotoError as e:
        messages.error(request, str(e))
        return False
    audit.log(request, 'VIP yuz rasmini yukladi', user, label=user.get_full_name(), target_type='photo')
    face_queue.enqueue_pending(user.pk)
    return True


@panel_required('devices.manage')
def vip_list(request):
    _owner_only(request)
    form = VipForm(request.POST or None, request.FILES or None)
    if request.method == 'POST' and form.is_valid():
        d = form.cleaned_data
        user = User(username=f'vip_{secrets.token_hex(5)}', first_name=d['first_name'].strip(), last_name=d['last_name'].strip(),
                    role=User.Role.VIP, access_id=next_vip_id())
        user.set_unusable_password()
        user.save()
        audit.log(request, "VIP qo'shdi", user, label=user.get_full_name(), target_type='vip')
        if d['photo'] and _apply_photo(request, user, d['photo']):
            messages.success(request, f"{user.get_full_name()} qo'shildi. Rasm barcha terminallarga navbat bilan yuboriladi.")
        else:
            messages.success(request, f"{user.get_full_name()} qo'shildi. Terminallarga yuborish uchun rasm yuklang.")
        return redirect('panel:vip_list')
    people = list(User.objects.filter(role=User.Role.VIP).order_by('-is_active', 'last_name', 'first_name'))
    state = statuses([u for u in people if u.is_active])
    terminals = face_queue.gateway_devices()
    rows = []
    for u in people:
        done = u.face_syncs.filter(ok=True, device__in=terminals).count() if u.photo else 0
        rows.append({'u': u, 'state': state.get(u.pk), 'done': done})
    return render(request, 'panel/vip.html', {'nav': 'devices', 'rows': rows, 'form': form, 'terminals': len(terminals),
                                              'queue': face_queue.summary(terminals)})


@require_POST
@panel_required('devices.manage')
def vip_photo(request, pk):
    _owner_only(request)
    user = _vip(pk)
    upload = request.FILES.get('photo')
    if not upload:
        messages.error(request, 'Rasm tanlanmadi')
    elif _apply_photo(request, user, upload):
        messages.success(request, f"{user.get_full_name()}: rasm saqlandi, barcha terminallarga yuboriladi.")
    return redirect('panel:vip_list')


@require_POST
@panel_required('devices.manage')
def vip_toggle(request, pk):
    """O'chirish — hamma terminaldan olib tashlanadi (hisob qoladi, qayta yoqsa bo'ladi); yoqish — qayta yuboriladi."""
    _owner_only(request)
    user = _vip(pk)
    user.is_active = not user.is_active
    user.save(update_fields=['is_active'])
    if user.is_active:
        face_queue.enqueue_pending(user.pk)
        audit.log(request, 'VIP ni qayta yoqdi', user, label=user.get_full_name(), target_type='vip')
        messages.success(request, f"{user.get_full_name()} yoqildi — rasm terminallarga qayta yuboriladi.")
    else:
        n = face_queue.release(user, branch_ids=_all_branches())
        audit.log(request, "VIP ni o'chirdi", user, label=user.get_full_name(), target_type='vip')
        messages.success(request, f"{user.get_full_name()} o'chirildi — {n} ta terminaldan olib tashlanadi.")
    return redirect('panel:vip_list')
