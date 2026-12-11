import re
import unicodedata

RULES_VERSION = 'a5-context-1.0'
ZWSP = '\u200b'
MODES = ('E1', 'E2', 'E2+', 'E2++', 'E3')


def standard_normalization(text: str) -> str:
    text = unicodedata.normalize('NFKC', text).lower()
    text = text.translate(str.maketrans({'أ':'ا', 'إ':'ا', 'آ':'ا', 'ی':'ي', 'ک':'ك'}))
    text = re.sub(r'[\u064b-\u0652ـ]', '', text)
    return re.sub(r'\s+', ' ', text).strip()


def context_aware_normalization(text: str) -> str:
    text = standard_normalization(text)
    for letters in (r'[a-z]', r'[\u0621-\u063a\u0641-\u064a]'):
        text = re.sub(r'(?<=' + letters + r')\u200b+(?=' + letters + r')', '', text)
    return text


def normalization_steps(text: str) -> list[dict]:
    steps = [('Original message', 'The text exactly as received.', text)]
    text = unicodedata.normalize('NFKC', text).lower()
    steps.append(('Unicode form and lower case', 'NFKC turns look-alike forms into standard ones; English becomes lower case.', text))
    text = text.translate(str.maketrans({'أ': 'ا', 'إ': 'ا', 'آ': 'ا', 'ی': 'ي', 'ک': 'ك'}))
    steps.append(('Unify Arabic letters', 'أ إ آ become ا; Persian ی and ک become ي and ك.', text))
    text = re.sub(r'[\u064b-\u0652ـ]', '', text)
    steps.append(('Remove diacritics and tatweel', 'Short-vowel marks and the stretching character ـ are removed.', text))
    text = re.sub(r'\s+', ' ', text).strip()
    steps.append(('Tidy spaces', 'Repeated spaces and line breaks become one space.', text))
    for letters in (r'[a-z]', r'[\u0621-\u063a\u0641-\u064a]'):
        text = re.sub(r'(?<=' + letters + r')\u200b+(?=' + letters + r')', '', text)
    steps.append(('E3: repair hidden spaces', 'A zero-width space between two letters of the same script is removed, so a '
                  'split word is joined again. Next to digits or between Arabic and English it is kept.', text))
    return [dict(step=name, explanation=why, text=value, changed=value != (steps[i - 1][2] if i else value))
            for i, (name, why, value) in enumerate(steps)]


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
