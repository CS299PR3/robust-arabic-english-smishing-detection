"""Normalization modes; E3 is the narrow same-script ZWSP pilot."""
import re
import unicodedata

RULES_VERSION = 'a5-context-1.0'
ZWSP = '\u200b'
MODES = ('E1', 'E2', 'E2+', 'E2++', 'E3')


def standard_normalization(text: str) -> str:
    """Identical rules to the existing test_standard_normalization.py."""
    text = unicodedata.normalize('NFKC', text).lower()
    text = text.translate(str.maketrans({'أ':'ا', 'إ':'ا', 'آ':'ا', 'ی':'ي', 'ک':'ك'}))
    text = re.sub(r'[\u064b-\u0652ـ]', '', text)
    return re.sub(r'\s+', ' ', text).strip()


def context_aware_normalization(text: str) -> str:
    """E3: remove U+200B runs only between supported same-script letters.

    Keep ZWSP at numeric and cross-script boundaries. This local heuristic
    cannot distinguish two same-script words from a split word; it is not
    full token protection or homoglyph normalization.
    """
    text = standard_normalization(text)
    for letters in (r'[a-z]', r'[\u0621-\u063a\u0641-\u064a]'):
        text = re.sub(r'(?<=' + letters + r')\u200b+(?=' + letters + r')', '', text)
    return text


def normalize_sms(text: str, mode: str = 'E3') -> str:
    if not isinstance(text, str):
        raise TypeError('SMS must be a string')
    if mode not in MODES:
        raise ValueError(f'Unknown normalization mode: {mode}')
    if mode == 'E1':
        return text
    if mode == 'E3':
        return context_aware_normalization(text)
    text = standard_normalization(text)
    if mode == 'E2+':
        return text.replace(ZWSP, '')
    if mode == 'E2++':
        return re.sub(r'\s+', ' ', text.replace(ZWSP, ' ')).strip()
    return text
