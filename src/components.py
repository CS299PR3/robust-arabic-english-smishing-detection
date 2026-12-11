from __future__ import annotations

import re
from urllib.parse import urlsplit

MAX_CHARS = 10_000
URL_RE = re.compile(r'(?i)(?:h(?:tt|xx)ps?://|www\.)[^\s<>"\'،؛؟]+')
EMAIL_RE = re.compile(r'(?i)\b[\w.+-]+@[\w.-]+\.[a-z]{2,}\b')
PHONE_RE = re.compile(r'(?<!\w)(?:\+966\s?|00966\s?|0)5\d{8}(?!\w)')
IBAN_RE = re.compile(r'(?i)(?<!\w)SA\d{2}(?:[ ]?\d){20}(?!\w)')
OTP_RE = re.compile(r'(?i)(?:\botp\b|verification code|رمز التحقق|رمز الدخول)\s*[:：-]?\s*(\d{4,8})(?!\d)')
AMOUNT_RE = re.compile(r'(?i)\d+(?:[.,٫]\d+)*\s*(?:SAR\b|ريال)')
NUMBER_RE = re.compile(r'\d+(?:[.,٫]\d+)*')
FIELDS = (('email', EMAIL_RE), ('iban', IBAN_RE), ('phone', PHONE_RE),
          ('amount', AMOUNT_RE), ('otp', OTP_RE), ('number', NUMBER_RE))


def _refang(raw: str) -> str:
    text = re.sub(r'(?i)^hxxp', 'http', raw)
    return text.replace('[.]', '.').replace('(.)', '.').replace('[dot]', '.')


def _is_defanged(raw: str) -> bool:
    return raw.lower().startswith('hxxp') or any(mark in raw for mark in ('[.]', '(.)', '[dot]'))


def _url(raw: str, start: int) -> dict | None:
    lookup = _refang(raw)
    if lookup.lower().startswith('www.'):
        lookup = 'https://' + lookup
    try:
        parts = urlsplit(lookup)
        host = (parts.hostname or '').rstrip('.')
        parts.port
        if not host or '\\' in lookup or any(ord(c) < 33 for c in lookup):
            return None
        ascii_host = host.encode('idna').decode('ascii').lower()
    except (ValueError, UnicodeError):
        return None
    return dict(raw=raw, host=host, ascii_host=ascii_host, scheme=parts.scheme,
                explicit_scheme=not raw.lower().startswith('www.'), defanged=_is_defanged(raw),
                userinfo=parts.username is not None,
                start=start, end=start + len(raw))


def decompose(text: str, sender: str = '') -> dict:
    if not isinstance(text, str) or not text.strip() or len(text) > MAX_CHARS:
        raise ValueError(f'Message must contain 1 to {MAX_CHARS:,} characters.')
    if not isinstance(sender, str) or len(sender) > 200:
        raise ValueError('Sender must be text of at most 200 characters.')
    urls, invalid, spans = [], [], []
    for m in URL_RE.finditer(text):
        raw = m.group().rstrip('.,;!?)}')
        if raw.endswith(']') and not raw.endswith('[.]'):
            raw = raw[:-1]
        spans.append(dict(kind='url', start=m.start(), end=m.start() + len(raw), text=raw))
        parsed = _url(raw, m.start())
        (urls if parsed else invalid).append(parsed or spans[-1])
    fields = []
    for kind, pattern in FIELDS:
        for m in pattern.finditer(text):
            start, end = m.span(1) if kind == 'otp' else m.span()
            if any(start < s['end'] and end > s['start'] for s in spans):
                continue
            span = dict(kind=kind, start=start, end=end, text=text[start:end])
            spans.append(span)
            fields.append(span)
    spans.sort(key=lambda s: s['start'])
    return dict(text=text, sender=sender, urls=urls, invalid_urls=invalid, fields=fields,
                protected_spans=spans)
