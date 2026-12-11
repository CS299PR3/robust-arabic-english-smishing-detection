from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path

from components import decompose

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / 'knowledge_base/entities.json'


SECURITY = re.compile(r'\botp\b|\bpin\b|password|verification code|security code|credential|'
                      r'كلمه المرور|كلمة المرور|رمز التحقق|رمز الدخول|الرقم السري|بيانات الحساب', re.I)
ACTION = re.compile(r'\b(?:share|send|provide|enter|submit|confirm|update)\b|'
                    r'شارك|ارسل|ارسال|ادخل|ادخال|قدم|زود|اكد|تاكيد|حدث|تحديث', re.I)
CAUTION = re.compile(r"\b(?:never|do not|don't|not share|will not ask)\b|"
                     r'لا تشارك|لا ترسل|عدم مشاركة|لن نطلب|لا تفصح|لا تعطي|لا تعط|احذر', re.I)
NOTICE = re.compile(r'\b(?:receipt|notification|reminder|appointment|purchase|deposit|confirmed)\b|'
                    r'اشعار|موعد|ايداع|شراء|تم استلام|تم تأكيد|تم تاكيد', re.I)
_MARKS = re.compile(r'[ؐ-ًؚ-ٰٟۖ-ۭـ]')
DIALECT = ('وش', 'ابغى', 'أبغى', 'الحين', 'مو', 'عساك', 'شلون', 'يعطيك', 'تبي', 'تبغى', 'ودي', 'هلا')


ARABIZI = {
    'عربي': ('3arabi', '3araby', '3arbi'), 'حبيبي': ('7abibi', '7abeby'),
    'مرحبا': ('mar7aba', 'mar7ba', 'mar7abah'), 'على': ('3ala', '3la', '3alaa'), 'عن': ('3an', '3n'),
    'مع': ('ma3', 'm3', 'ma3a'), 'عبر': ('3abr', '3aber'), 'خلال': ('5ilal', '5elal', '5lal'),
    'ساعة': ('sa3a', 'sa3ah', 'sa3at'), 'عادي': ('3adi', '3ady'), 'عند': ('3ind', '3nd', '3end'),
    'بعد': ('ba3d', 'b3d', 'ba3ad'), 'قبل': ('8abl', '8bel', '8bl'), 'فقط': ('fa8at', 'fa8a6', 'f8t'),
    'خدمة': ('5idma', '5edma', '5adma'), 'تطبيق': ('ta6bee8', 'ta6bi8', 't6bi8'), 'عرض': ('3ard', '3ar6'),
    'خصم': ('5asm', '5a9m', '5sm'), 'صالح': ('9ale7', '9ali7'), 'صالحة': ('9al7a', '9al7ah'),
    'صباح': ('9aba7', '9ba7'), 'مساء': ('masa2', 'masa2a'), 'طريق': ('6aree8', '6ari8'),
    'حساب': ('7isab', '7sab', '7esab'), 'حسابك': ('7isabak', '7sabk', '7esabk'),
    'تحديث': ('ta7deeth', 'ta7dith', 't7dith', 'ta7deet'), 'تحقق': ('ta7a88u8', 'ta7a9o9', 't7a88o8'),
    'رقم': ('ra8m', 'r8m', 'ra8am'), 'خاص': ('5a9', '5as'), 'الخاص': ('al5a9', 'el5as'),
    'العميل': ('al3ameel', 'al3amil'), 'عزيزي': ('3azizi', '3azeezi'),
    'معلومات': ('ma3lumat', 'ma3loomat', 'm3lomat'), 'حماية': ('7imaya', '7emaya'), 'دفع': ('daf3', 'df3'),
    'صح': ('9a7', '9a77'), 'حجز': ('7ajz', '7gz'), 'موعد': ('maw3id', 'mow3ed', 'mo3ed'),
    'الآن': ('al2an', 'al2aan'), 'خارج': ('5arij', '5arej'), 'داخل': ('da5il', 'da5el'),
}
ARABIZI_LEXICON = {form: arabic for arabic, forms in ARABIZI.items() for form in forms}
_ARABIZI_TOKEN = re.compile(r'(?<![\w])(?=[a-z0-9]*[2356789])(?=[a-z0-9]*[a-z])[a-z0-9]{3,}(?![\w])')


def _key(text: str) -> str:
    return ' '.join(unicodedata.normalize('NFC', text).casefold().split())


def _plain(text: str) -> str:
    text = ''.join(c for c in unicodedata.normalize('NFKC', text) if unicodedata.category(c) != 'Cf')
    return _MARKS.sub('', text).translate(str.maketrans('أإآٱى', 'ااااي')).lower()


def _edit_distance(a: str, b: str) -> int:
    last = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        row = [i]
        for j, cb in enumerate(b, 1):
            row.append(min(row[-1] + 1, last[j] + 1, last[j - 1] + (ca != cb)))
        last = row
    return last[-1]


def load_registry(path: Path = REGISTRY) -> list[dict]:
    return json.loads(path.read_text(encoding='utf-8'))['entities']


def identify(sender: str, text: str, registry: list[dict]) -> dict:
    sender_key, text_key = _key(sender), _key(text)
    claimed = [e for e in registry if sender_key and sender_key in {_key(a) for a in e['aliases']}]
    mentioned = [e['id'] for e in registry
                 if any(re.search(r'(?<!\w)' + re.escape(_key(a)) + r'(?!\w)', text_key) for a in e['aliases'])]
    lookalike = sorted({e['id'] for e in registry for a in e['aliases'] if sender_key and not claimed
                        and min(len(a), len(sender_key)) >= 5 and _edit_distance(_key(a), sender_key) == 1})
    return dict(claimed_entity=claimed[0]['id'] if len(claimed) == 1 else None, mentioned_entities=mentioned,
                possible_lookalike_entities=lookalike, authenticated=False)


def domain_check(urls: list[dict], identity: dict, registry: list[dict]) -> list[dict]:
    reference, basis = identity['claimed_entity'], 'sender'
    if reference is None and len(identity['mentioned_entities']) == 1:
        reference, basis = identity['mentioned_entities'][0], 'mentioned in text'
    entity = next((e for e in registry if e['id'] == reference), None)
    rows = []
    for u in urls:
        host = u['ascii_host']
        if entity is None:
            status = 'NO_REFERENCE_ENTITY'
        elif host in entity['official_hosts'] or host in entity.get('authorized_external_hosts', []):
            status = 'OFFICIAL_HOST'
        else:
            status = 'NOT_OFFICIAL_HOST'
        if u['userinfo'] or u['scheme'] != 'https' or not u['explicit_scheme'] or any(ord(c) > 127 for c in u['host']):
            status = status if status == 'NOT_OFFICIAL_HOST' else 'REVIEW_REQUIRED'
        rows.append(dict(host=host, entity=reference, basis=basis if entity else None, status=status,
                         proves_safety=False))
    return rows


def arabizi_tokens(text: str) -> list[tuple[str, str]]:
    return [(m.group(), ARABIZI_LEXICON[m.group()]) for m in _ARABIZI_TOKEN.finditer(text.lower())
            if m.group() in ARABIZI_LEXICON]


def intent(text: str) -> dict:
    t = _plain(text)
    sensitive, action, caution = bool(SECURITY.search(t)), bool(ACTION.search(t)), bool(CAUTION.search(t))
    return dict(sensitive_request=sensitive, call_to_action=action, caution_language=caution,
                sensitive_action_without_caution=sensitive and action and not caution,
                notice=bool(NOTICE.search(t)))


def analyze(text: str, sender: str = '', registry: list[dict] | None = None) -> dict:
    registry = load_registry() if registry is None else registry
    parts = decompose(text, sender)
    who = identify(sender, text, registry)
    return dict(components=parts, identity=who, domains=domain_check(parts['urls'], who, registry),
                arabizi=arabizi_tokens(text), dialect_markers=[w for w in DIALECT if re.search(
                    r'(?<!\w)' + re.escape(w) + r'(?!\w)', text)], intent=intent(text))
