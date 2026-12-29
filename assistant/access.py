"""Yordamchi kimga ochiq va hisobot kimning ko'zi bilan hisoblanadi."""
import copy

from org.scope import branches_for
from panel.access import is_owner

from .models import AssistantAccess


def allowed(user):
    return bool(user and user.is_active and is_owner(user) and AssistantAccess.objects.filter(user=user).exists())


def orgs(user):
    """Foydalanuvchi ko'ra oladigan tashkilotlar: [(Organization, [filial id lari])]."""
    out = {}
    for b in branches_for(user).select_related('organization').order_by('organization__order', 'organization__name', 'pk'):
        out.setdefault(b.organization_id, (b.organization, []))[1].append(b.pk)
    return list(out.values())


def scoped(user, branch_ids):
    """Shu foydalanuvchi, lekin faqat berilgan filiallar ko'rinadi (paneldagi «ish maydoni» bilan bir xil yo'l)."""
    u = copy.copy(user)
    u._scope_ids = list(branch_ids)
    return u
