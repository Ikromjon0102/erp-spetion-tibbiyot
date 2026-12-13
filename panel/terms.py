"""Panel atamalari tashkilot turiga qarab (founder 2026-12-13): maktabda «sinf», bog'cha va o'quv markazda «guruh».

Shablonlarda `{{ term.Sinflar }}` kabi (panel/context.py beradi). Ish maydonida maktab bo'lsa (yoki hammasi aralash) —
maktab atamalari; faqat bog'cha/markaz bo'lsa — guruh atamalari. O'quvchini chiqarish: maktabdan / bog'chadan / markazdan.
"""
import re

SCHOOL = {
    'sinf': 'sinf', 'Sinf': 'Sinf', 'sinflar': 'sinflar', 'Sinflar': 'Sinflar', 'sinfi': 'sinfi', 'sinfsiz': 'sinfsiz',
    'Sinfsiz': 'Sinfsiz', 'barcha': 'Barcha sinflar', 'qoshish': "Sinf qo'shish", 'yoq': "Sinflar yo'q",
    'org': 'maktab', 'Org': 'Maktab', 'orgda': 'maktabda', 'orgga': 'maktabga', 'orgdan': 'maktabdan',
    'Orgdan': 'Maktabdan', 'Orgga': 'Maktabga', 'egasi': 'maktab egasi',
}
GROUP = {
    **SCHOOL,
    'sinf': 'guruh', 'Sinf': 'Guruh', 'sinflar': 'guruhlar', 'Sinflar': 'Guruhlar', 'sinfi': 'guruhi', 'sinfsiz': 'guruhsiz',
    'Sinfsiz': 'Guruhsiz', 'barcha': 'Barcha guruhlar', 'qoshish': "Guruh qo'shish", 'yoq': "Guruhlar yo'q",
}
CENTER = {**GROUP, 'org': 'markaz', 'Org': 'Markaz', 'orgda': 'markazda', 'orgga': 'markazga', 'orgdan': 'markazdan',
          'Orgdan': 'Markazdan', 'Orgga': 'Markazga', 'egasi': 'rahbariyat'}
KINDERGARTEN = {**GROUP, 'org': "bog'cha", 'Org': "Bog'cha", 'orgda': "bog'chada", 'orgga': "bog'chaga", 'orgdan': "bog'chadan",
                'Orgdan': "Bog'chadan", 'Orgga': "Bog'chaga", 'egasi': 'rahbariyat'}


def terms_for(kinds):
    kinds = set(kinds or ())
    if not kinds or 'school' in kinds:
        return SCHOOL
    if kinds == {'center'}:
        return CENTER
    if kinds == {'kindergarten'}:
        return KINDERGARTEN
    return GROUP


def scope_kinds(scope):
    if scope is None:
        return set()
    orgs = [scope.org] if getattr(scope, 'org', None) is not None else [t['org'] for t in scope.tree]
    return {o.kind for o in orgs}


def terms_of(request):
    return terms_for(scope_kinds(getattr(request, 'scope', None)))


def terms_of_org(org):
    return terms_for({org.kind} if org is not None else set())


_SINF = re.compile(r"\b([Ss])inf")
_MAKTAB = re.compile(r"\b([Mm])aktab(?! egasi)")


def localize(text, term):
    """Maktab matnini (Python'dagi xabar, forma yorlig'i) tashkilot turiga moslaydi: «sinf…» → «guruh…», «maktab…» → «markaz…»."""
    if term is SCHOOL or not text:
        return text
    org = term['org']
    text = _SINF.sub(lambda m: 'Guruh' if m.group(1) == 'S' else 'guruh', str(text))
    return _MAKTAB.sub(lambda m: (org[0].upper() + org[1:]) if m.group(1) == 'M' else org, text)


def localize_form(form, request_or_term):
    """Forma yorliqlari, izohlari va bo'sh tanlov matnlari."""
    term = request_or_term if isinstance(request_or_term, dict) else terms_of(request_or_term)
    if term is SCHOOL:
        return form
    for f in form.fields.values():
        f.label = localize(f.label, term)
        f.help_text = localize(f.help_text, term)
        if getattr(f, 'empty_label', None):
            f.empty_label = localize(f.empty_label, term)
    return form
