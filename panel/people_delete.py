"""Ustoz va xodimni butunlay o'chirish (2026-12-08). Faqat izi yo'q hisob o'chadi (adashib yoki ikki marta qo'shilgan): oylik, dars,
baho, to'lov tarixi bor odam nofaol holda saqlanadi — hisobotlar buzilmasin. Ikkala holda ham yuzi terminallardan olinadi."""
from django.db import transaction

from academics.models import Teaching
from access import face_queue
from billing.models import Payment
from finance.models import Expense, Payslip, SalaryPayment
from journal.models import Attendance, Grade, Homework

from .branch_assign import editable_branches

HISTORY = [
    ('oylik hisoblari', Payslip, 'employee'), ('biriktirilgan darslar', Teaching, 'teacher'), ("qo'ygan baholari", Grade, 'created_by'),
    ('belgilagan davomati', Attendance, 'marked_by'), ('bergan vazifalari', Homework, 'created_by'),
    ("qabul qilgan to'lovlari", Payment, 'received_by'), ("bekor qilgan to'lovlari", Payment, 'voided_by'),
    ('kiritgan xarajatlari', Expense, 'created_by'), ("to'lagan oyliklari", SalaryPayment, 'created_by'),
]


def history(user):
    """O'chirishga to'sqinlik qiladigan izlar (matnlar ro'yxati); bo'sh bo'lsa — o'chirsa bo'ladi."""
    out = [label for label, model, field in HISTORY if model.objects.filter(**{field: user}).exists()]
    if user.has_children:
        out.append('farzandlari (ota-ona sifatida)')
    return out


def outside(editor, user):
    """Odam tahrirlovchiga ruxsat berilmagan filialda ham ishlaydimi."""
    return bool(set(user.branches.values_list('pk', flat=True)) - {b.pk for b in editable_branches(editor)})


def delete_person(user):
    """Hisobni butunlay o'chiradi; nechta terminaldan olinishini qaytaradi. Tekshiruvlar — chaqiruvchida."""
    storage, name = (user.photo.storage, user.photo.name) if user.photo else (None, '')
    with transaction.atomic():
        terminals = face_queue.release(user, branch_ids=set(user.branches.values_list('pk', flat=True)), gone=True)
        user.delete()
        if name:
            transaction.on_commit(lambda: storage.delete(name))
    return terminals


def deactivated(user):
    """Hisob nofaol qilindi: terminallardan olinadi."""
    return face_queue.release(user, branch_ids=set(user.branches.values_list('pk', flat=True)))


def terminal_note(n):
    return f" Yuzi {n} ta terminaldan ham o'chiriladi." if n else ''
