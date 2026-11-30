"""Voqealar bo'yicha ota-onalarga xabar: kelish/ketish, baho, vazifa, e'lon."""
from datetime import timedelta

from django.db.models.signals import post_save
from django.dispatch import receiver
from django.utils import timezone

from access.models import AccessEvent, PresenceNotice, effective_direction, leave_from, org_of_student
from journal.models import Grade, Homework
from notices.models import Announcement

from .services import esc, notify


def _parents(student):
    return list(student.parents.all())


def access_text(student, kind, when):
    name = esc(student.user.get_full_name())
    t = timezone.localtime(when).strftime('%H:%M')
    org = esc(student.branch.organization.label) if student.branch_id else ''
    where = f' · {org}' if org else ''          # bir nechta tashkilotda farzandi bor ota-ona qaysidan ekanini bilsin
    if kind == 'in':
        return f'✅ <b>{name}</b> {t} da keldi{where}'
    return f'🚪 <b>{name}</b> {t} da chiqdi{where}'


def notify_presence(student, kind, when, date):
    """Kuniga har turdan bitta xabar (takroriy skanlar xabar bermaydi). Xabar yuborilsa True."""
    _, new = PresenceNotice.objects.get_or_create(student=student, date=date, kind=kind)
    if new:
        notify(_parents(student), access_text(student, kind, when), f'/oquvchi/{student.pk}/')
    return new


@receiver(post_save, sender=AccessEvent)
def on_access(sender, instance, created, **kw):
    """Keldi: kunning birinchi kirish skani. Chiqdi: faqat sozlangan vaqtdan (boshlang'ich 16:00) keyingi birinchi chiqish skani;
    undan oldingi chiqishlar tanaffus hisoblanadi (ularni `send_leave_notices` buyrug'i shu vaqt kelganda hal qiladi)."""
    if not created or not instance.student_id or instance.occurred_at < timezone.now() - timedelta(minutes=30):
        return
    local = timezone.localtime(instance.occurred_at)
    after = local.time() >= leave_from(org_of_student(instance.student))
    if instance.direction == 'out' and after:
        kind = 'left'
    elif not after or effective_direction(instance.direction, local) == 'in':
        kind = 'in'               # kunning birinchi skani — keldi (xabar kuniga bitta; keyingilari jim)
    else:
        return
    notify_presence(instance.student, kind, instance.occurred_at, local.date())


@receiver(post_save, sender=Grade)
def on_grade(sender, instance, created, **kw):
    if not created:
        return
    note = f'\n💬 {esc(instance.comment)}' if instance.comment else ''
    notify(_parents(instance.student),
           f'📝 <b>{esc(instance.student.user.get_full_name())}</b> — {esc(instance.teaching.subject)}: '
           f'<b>{instance.score}</b>{note}', f'/oquvchi/{instance.student_id}/')


@receiver(post_save, sender=Homework)
def on_homework(sender, instance, created, **kw):
    if not created:
        return
    from accounts.models import User
    parents = User.objects.filter(children__group=instance.teaching.group).distinct()
    notify(parents, f'📚 Yangi vazifa — <b>{esc(instance.teaching.subject)}</b> '
                    f'(muddat: {instance.due_date:%d.%m})\n{esc(instance.text[:300])}', '/')


@receiver(post_save, sender=Announcement)
def on_announcement(sender, instance, created, **kw):
    if not created or instance.audience == 'students' or instance.title.startswith('[Sinov]'):
        return
    from notices.services import recipients_of
    notify(recipients_of(instance), f'📢 <b>{esc(instance.title)}</b>\n{esc(instance.body[:600])}', '/elonlar/')
