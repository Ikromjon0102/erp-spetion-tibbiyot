import json
from django.db import connection
from django.utils import timezone
connection.cursor().execute('SET default_transaction_read_only = on')
from accounts.models import Student
from billing import services as S
from billing.models import Charge
from org.models import Branch, Organization
ids = list(Student.objects.exclude(user__username__startswith='sinov_').values_list('pk', flat=True))
active = set(Student.objects.filter(pk__in=ids, user__is_active=True).values_list('pk', flat=True))
missing = []
old = Charge.objects.bulk_create
type(Charge.objects).bulk_create = lambda self, objs, **k: missing.extend(objs)
S._ensure_charges(sorted(active))
S.ensure_charges = lambda *a, **k: 0
sums = S.summaries(ids)
br = {b.pk: b for b in Branch.objects.select_related('organization')}
out = []
for s in Student.objects.filter(pk__in=[i for i in ids if sums[i]['debt'] > 0]).select_related('user', 'group', 'branch__organization').prefetch_related('parents', 'enrollments__group'):
    a = S.account(s)
    p = list(s.parents.all())
    out.append(dict(id=s.pk, name=f'{s.user.last_name} {s.user.first_name}'.strip(), active=s.pk in active, left=str(s.left_at or ''),
        group=s.group.name if s.group else s.left_group_name, branch=s.branch_id,
        parents=[[x.get_full_name(), x.phone] for x in p], phone=s.user.phone,
        debt=int(sums[s.pk]['debt']), overdue=int(sums[s.pk]['overdue']),
        rows=[dict(m=str(r['charge'].month), b=r['branch_id'], g=r['charge'].group.name if r['charge'].group_id and r['charge'].group else '',
                   amount=int(r['charge'].amount), paid=int(r['paid']), debt=int(r['debt']), over=bool(r['overdue'])) for r in a['rows']]))
print('@@' + json.dumps(dict(at=str(timezone.localtime()), n_active=len(active), missing=[[str(c.month), int(c.amount), c.student_id] for c in missing],
    branches={k: [b.name, b.organization_id] for k, b in br.items()}, orgs={o.pk: [o.name, o.short_name, o.kind] for o in Organization.objects.all()},
    act_by_org={o.pk: Student.objects.filter(pk__in=active, branch__organization=o).count() for o in Organization.objects.all()}, st=out), ensure_ascii=False))
