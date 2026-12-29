from collections import Counter
from datetime import timedelta
from django.db.models import Count, Max, Q
from django.utils import timezone
from access.models import AccessEvent, Device, FaceTask
from accounts.models import Student
from billing.models import Charge, Payment
from ops.models import HealthSample, UptimeEvent
from sms.models import SmsMessage

now = timezone.now(); today = timezone.localdate(); day = now - timedelta(hours=24); month = today.replace(day=1)
loc = lambda t: timezone.localtime(t).strftime('%d.%m %H:%M') if t else "yo'q"
who = lambda s: f'{s.user.last_name} {s.user.first_name} ({s.group or "guruhsiz"}, {s.branch.organization.short_name})'
print('## Vaqt', loc(now), ['du', 'se', 'cho', 'pa', 'ju', 'sha', 'ya'][today.weekday()])
h = HealthSample.objects.first()
print('## Server surati', loc(h.at) if h else "yo'q", str(h.data)[:900] if h else '')
print('## Uzilishlar (24 soat yoki davom etayotgan)')
for e in UptimeEvent.objects.filter(Q(started_at__gte=day) | Q(ended_at=None))[:15]: print('-', e.target, loc(e.started_at), '→', loc(e.ended_at) if e.ended_at else 'DAVOM ETMOQDA', e.reason)
print('## Terminallar: oxirgi signal | oxirgi skan | bugungi skanlar | rasm navbati')
ev = dict(AccessEvent.objects.values_list('device').annotate(m=Max('occurred_at')))
td = Counter(AccessEvent.objects.filter(occurred_at__date=today).values_list('device', flat=True))
ft = Counter(FaceTask.objects.values_list('device', flat=True))
for d in Device.objects.filter(is_active=True).select_related('branch__organization').order_by('branch', 'direction', 'name'):
    print('-', d.branch.organization.short_name if d.branch_id else '—', '|', d.name, '|', loc(d.last_seen), '|', loc(ev.get(d.pk)), '|', td[d.pk], '|', ft[d.pk])
print('rasm navbatidagi xatolar:', Counter(FaceTask.objects.exclude(error='').values_list('error', flat=True)).most_common(4))
sms = SmsMessage.objects.filter(created_at__gte=day)
print('## SMS 24 soat', dict(sms.values_list('status').annotate(n=Count('id'))), 'xatolar:', Counter(sms.filter(status='failed').values_list('error', flat=True)).most_common(3),
      'navbatda 1 soatdan ortiq:', SmsMessage.objects.filter(status='queued', created_at__lt=now - timedelta(hours=1)).count())
print("## To'lovlar")
p = Payment.objects.filter(voided=False, created_at__gte=day).select_related('student__user', 'student__group', 'student__branch__organization')
print('24 soatda:', p.count())
for r in p.values('student', 'amount').annotate(n=Count('id')).filter(n__gt=1):
    print("- BIR XIL TO'LOV 2+ marta:", who(Student.objects.get(pk=r['student'])), int(r['amount']), 'x', r['n'])
print('## Hisoblar,', month.strftime('%m.%Y'))
c = Charge.objects.filter(month=month, cancelled=False)
for r in c.values('student', 'group').annotate(n=Count('id')).filter(n__gt=1)[:15]: print('- TAKRORIY HISOB:', who(Student.objects.get(pk=r['student'])), 'x', r['n'])
for x in c.filter(group__isnull=False, student__branch__organization__kind='school').select_related('student__user')[:15]: print("- MAKTABDA QO'SHIMCHA GURUH HISOBI:", who(x.student), int(x.amount))
act = Student.objects.filter(user__is_active=True, left_at__isnull=True, group__isnull=False).exclude(user__username__startswith='sinov_').filter(Q(joined_on=None) | Q(joined_on__lte=today))
no = act.exclude(pk__in=c.values('student')).select_related('user', 'group', 'branch__organization')
print("shu oy hisobi yo'q, o'qiyotgan:", no.count(), dict(Counter(s.branch.organization.short_name for s in no)))
for s in no[:12]: print('-', who(s))
