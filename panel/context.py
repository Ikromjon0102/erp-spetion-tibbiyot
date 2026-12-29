from .access import has_panel, is_owner, perms_of, profile_of
from .terms import scope_kinds, terms_for


def panel_context(request):
    """Barcha shablonlar uchun: foydalanuvchida panel bormi, qaysi ruxsatlari bor va lavozimi (menyu uchun)."""
    user = getattr(request, 'user', None)
    if user is None or not user.is_authenticated:
        return {'panel_access': False, 'panel_can': set(), 'panel_owner': False, 'panel_position': ''}
    if not has_panel(user):
        return {'panel_access': False, 'panel_can': set(), 'panel_owner': False, 'panel_position': ''}
    profile = profile_of(user)
    position = 'Texnik administrator' if user.is_superuser and not profile else (profile.position.name if profile else '')
    owner = is_owner(user)
    scope = getattr(request, 'scope', None)
    from .models import ThreadMember
    from .views_inbox import unread_count
    from sms.failed import count_for
    perms = perms_of(user)
    return {'panel_access': True, 'panel_can': perms, 'panel_owner': owner, 'panel_position': position, 'scope': scope,
            **_section_nav(perms, scope), 'term': terms_for(scope_kinds(scope)),
            # founder «Rahbariyat» rejimi: hamma tashkilot tanlanganda ixcham menyu (raqamlar, xabarlar, tashkilotlar, moliya)
            'founder_lean': bool(owner and scope is not None and scope.is_all and len(scope.tree) > 1),
            'sms_failed_n': count_for(user) if 'sms.send' in perms else 0,
            'inbox_unread': unread_count(user), 'inbox_has': owner or ThreadMember.objects.filter(user=user).exists()}


def _section_nav(perms, scope):
    """Tashkilot turiga bog'liq menyu bo'limlari (foydalanuvchi qarori, 2026-12-03): «Galereya» — faqat bog'cha, «Taomnoma» —
    markazda yo'q, markazda ularning o'rnida «Kurslar va narxlar» (narx sozlash huquqi bilan). Ish maydonidagi tashkilot(lar)ga qarab."""
    if scope is None:
        return {'courses_nav': False, 'gallery_nav': 'gallery.view' in perms, 'meals_nav': 'meals.view' in perms, 'waiting_nav': False,
                'exams_nav': 'exams.view' in perms}
    orgs = [scope.org] if getattr(scope, 'org', None) is not None else [t['org'] for t in scope.tree]
    kinds = {o.kind for o in orgs}
    return {'courses_nav': 'payments.settings' in perms and 'center' in kinds,
            'gallery_nav': 'gallery.view' in perms and 'kindergarten' in kinds,
            'meals_nav': 'meals.view' in perms and bool(kinds - {'center'}),
            'waiting_nav': 'students.view' in perms and 'center' in kinds,       # «Kutayotganlar» — o'quv markaz (2026-12-10)
            'exams_nav': 'exams.view' in perms and 'school' in kinds}           # imtihon natijalari — maktab (2026-12-12)
