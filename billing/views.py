from django.contrib.auth.views import redirect_to_login
from django.core.exceptions import PermissionDenied
from django.shortcuts import get_object_or_404, render
from django.urls import reverse

from accounts.models import Student
from panel.access import can

from .models import Payment


DAY_ABBR = ['Du', 'Se', 'Chor', 'Pay', 'Ju', 'Sha']


def course_days(days):
    """Dars kunlari: {0,2,4} → «Toq kunlar», {1,3,5} → «Juft kunlar», aks holda qisqa kunlar ro'yxati."""
    days = sorted(set(days))
    if days == [0, 2, 4]:
        return 'Toq kunlar'
    if days == [1, 3, 5]:
        return 'Juft kunlar'
    if days == list(range(6)):
        return 'Har kuni'
    return ', '.join(DAY_ABBR[d] for d in days if 0 <= d < 6)


def receipt_extra(student, payment=None):
    """Termal (yonboshiga) chek uchun: filial (to'lov qaysi kassaga tushgan), ota-ona telefoni, o'quv markazda — o'qituvchilar
    va kurs kunlari (boshqa filial kassasidagi to'lov — o'sha filialdagi guruhi bo'yicha)."""
    from academics.models import Enrollment, Lesson, Teaching
    branch = (payment.branch if payment is not None and payment.branch_id else None) or student.branch
    org = branch.organization if branch else None
    parent = student.parents.exclude(phone='').order_by('pk').first()
    extra = {'org': org, 'branch': branch, 'parent_phone': parent.phone if parent else '', 'teachers': [], 'days': '', 'groups': []}
    # shu filialdagi hamma guruhlari: asosiysi (shu filialda bo'lsa) va qo'shimchalari — chekda har biri ustozi va kunlari bilan (18.12)
    ids = [student.group_id] if student.group_id and (branch is None or branch.pk == student.branch_id) else []
    ids += [g for g in Enrollment.objects.filter(student=student, left_on__isnull=True, **({'group__branch': branch} if branch else {}))
            .order_by('joined_on', 'pk').values_list('group_id', flat=True) if g not in ids]
    if org and org.kind == org.Kind.CENTER and ids:
        from academics.models import Group
        names_of = {g.pk: g.name for g in Group.objects.filter(pk__in=ids)}
        for group_id in ids:
            names = []
            for t in Teaching.objects.filter(group_id=group_id, teacher__isnull=False).select_related('teacher').order_by('pk'):
                n = f'{t.teacher.first_name} {t.teacher.last_name}'.strip() or t.teacher.username
                if n not in names:
                    names.append(n)
            days = course_days(Lesson.objects.filter(teaching__group_id=group_id, active=True).values_list('weekday', flat=True))
            extra['groups'].append({'name': names_of.get(group_id, ''), 'teachers': names, 'days': days})
        extra['teachers'], extra['days'] = extra['groups'][0]['teachers'], extra['groups'][0]['days']
    return extra


def receipt(request, pk, pay):
    """To'lov cheki: o'quvchining ota-onasi, maktab ma'muriyati yoki to'lovlarni ko'rish ruxsati bor xodim ko'ra oladi."""
    if not request.user.is_authenticated:
        return redirect_to_login(request.get_full_path())
    student = get_object_or_404(Student.objects.select_related('user', 'group', 'branch__organization'), pk=pk)
    user = request.user
    from org.scope import can_access_branch
    p = get_object_or_404(Payment.objects.select_related('received_by', 'branch__organization'), pk=pay, student=student)
    staff_ok = (user.is_school_admin or can(user, 'payments.view')) and (
        can_access_branch(user, student.branch_id) or (p.branch_id and can_access_branch(user, p.branch_id)))
    allowed = student.parents.filter(pk=user.pk).exists() or staff_ok
    if not allowed:
        raise PermissionDenied
    if p.voided and not staff_ok:
        # ota-ona eski havola bilan bekor qilingan chekni ochdi — «bekor qilingan» shtampi o'rniga betaraf izoh
        return render(request, 'billing/receipt.html', {'p': p, 'student': student, 'back': request.META.get('HTTP_REFERER') or '/',
                                                        'corrected': True})
    back = request.META.get('HTTP_REFERER') or '/'
    debtors = None
    if can(user, 'payments.view') and '/panel/' in back:
        # Paneldan kelgan xodim: "Orqaga" to'lov formasiga qaytarmasin (ikki marta qabul qilib qo'ymaslik uchun)
        if '/tolovlar/oquvchi/' in back:
            back = reverse('panel:finance')
        debtors = reverse('panel:debtors')
    extra = receipt_extra(student, p)
    center = bool(extra['org'] and extra['org'].kind == extra['org'].Kind.CENTER)
    # O'quv markaz va filiallarida Xprinter 58 mm, qolgan tashkilotlarda 80 mm (founder, 2026-12-10). Tanlov tashkilot turi
    # bo'yicha alohida saqlanadi: markaz kassasida oldin bosilgan «80» yangi standartni yopib qo'ymasin.
    paper = ('58' if center else '80') if staff_ok else 'a4'
    return render(request, 'billing/receipt.html', {'p': p, 'student': student, 'back': back, 'debtors': debtors,
                                                    'default_paper': paper, 'paper_key': 'receiptPaper2' + ('-58' if center else ''),
                                                    'qr': _verify_qr(request, p), **extra})


def _verify_qr(request, payment):
    from .verify import qr_svg, receipt_token
    return qr_svg(request.build_absolute_uri(reverse('receipt_verify', args=[receipt_token(payment)])))


def receipt_verify(request, token):
    """Chekdagi QR → ochiq sahifa: chek haqiqiymi (kirishsiz; shaxsiy ma'lumot minimal)."""
    from django.http import Http404
    from .verify import payment_pk
    pk = payment_pk(token)
    if pk is None:
        raise Http404
    p = get_object_or_404(Payment.objects.select_related('student__user', 'student__branch__organization', 'branch__organization'), pk=pk)
    u = p.student.user
    name = f'{u.last_name} {u.first_name[:1]}.'.strip() if u.first_name else u.last_name
    branch = p.branch or p.student.branch
    resp = render(request, 'billing/receipt_verify.html', {'p': p, 'name': name, 'branch': branch,
                                                           'org': branch.organization if branch else None})
    resp['X-Robots-Tag'] = 'noindex, nofollow'
    return resp
