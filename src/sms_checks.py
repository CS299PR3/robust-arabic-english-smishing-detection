"""Input validation and Unicode safety findings for one pasted SMS.

Standard library only. Nothing here changes the text that is classified:
findings are shown to the user next to the prediction.
"""
from __future__ import annotations

import csv
import io
import re
import unicodedata
from dataclasses import dataclass

MAX_CHARS = 4096
MAX_MESSAGES = 1000

# Invisible format characters often used to split words (Unicode category Cf).
INVISIBLE = {
    '​': 'ZWSP', '‌': 'ZWNJ', '‍': 'ZWJ',
    '⁠': 'WJ', '﻿': 'BOM', '­': 'SHY',
}
# Bidirectional controls that can reorder what the reader sees ("Trojan Source").
BIDI = {
    '‪': 'LRE', '‫': 'RLE', '‬': 'PDF', '‭': 'LRO', '‮': 'RLO',
    '⁦': 'LRI', '⁧': 'RLI', '⁨': 'FSI', '⁩': 'PDI',
    '‎': 'LRM', '‏': 'RLM',
}
_WORD = re.compile(r'\S+')


@dataclass(frozen=True)
class Finding:
    kind: str      # 'invisible' | 'bidi' | 'mixed-script'
    code: str      # short name, e.g. ZWSP, RLO, ARABIC+LATIN
    position: int  # character offset in the original text
    detail: str


def validate_sms(text: object, max_chars: int = MAX_CHARS) -> str:
    """Return the SMS unchanged if it is acceptable input, else raise ValueError."""
    if not isinstance(text, str):
        raise ValueError('SMS must be text.')
    if not text.strip():
        raise ValueError('Enter a non-empty SMS.')
    if len(text) > max_chars:
        raise ValueError(f'SMS is longer than {max_chars} characters.')
    if any(unicodedata.category(c) == 'Cc' and c not in '\n\r\t' for c in text):
        raise ValueError('SMS contains control characters.')
    if not any(c.isalnum() for c in text):  # e.g. only invisible characters (from Abdulaziz's adapter)
        raise ValueError('SMS needs at least one letter or digit.')
    return text


def _script(char: str) -> str | None:
    if not char.isalpha():
        return None
    name = unicodedata.name(char, '')
    for script in ('ARABIC', 'LATIN', 'CYRILLIC', 'GREEK'):
        if name.startswith(script):
            return script
    return 'OTHER'


def inspect_sms(text: str) -> list[Finding]:
    """List invisible characters, bidi controls and words that mix scripts."""
    findings = []
    for i, char in enumerate(text):
        if char in INVISIBLE:
            findings.append(Finding('invisible', INVISIBLE[char], i, f'U+{ord(char):04X}'))
        elif char in BIDI:
            findings.append(Finding('bidi', BIDI[char], i, f'U+{ord(char):04X} can reorder displayed text'))
    for match in _WORD.finditer(text):
        word = ''.join(c for c in match.group() if c not in INVISIBLE)
        scripts = sorted({s for s in map(_script, word) if s})
        if len(scripts) > 1 and not word.lower().startswith(('http', 'hxxp', 'www')):
            findings.append(Finding('mixed-script', '+'.join(scripts), match.start(),
                                    'one word mixes scripts (possible homoglyph or hidden split)'))
    return findings


def show_invisible(text: str) -> str:
    """Make invisible and bidi characters visible for display, e.g. ⟨ZWSP⟩."""
    marks = {**INVISIBLE, **BIDI}
    return ''.join(f'⟨{marks[c]}⟩' if c in marks else c for c in text)


def read_messages(filename: str, data: bytes, max_messages: int = MAX_MESSAGES) -> tuple[list[str], list[str]]:
    """Messages from an uploaded file: .txt has one SMS per line, .csv needs a `text` column.

    Returns (valid messages, notes on skipped lines). Raises ValueError for an unreadable file.
    """
    for encoding in ('utf-8-sig', 'cp1256'):  # cp1256: Arabic files saved by older Windows tools
        try:
            content = data.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    else:
        raise ValueError('File is not UTF-8 or Windows Arabic (cp1256) text.')
    if filename.lower().endswith('.csv'):
        rows = list(csv.DictReader(io.StringIO(content)))
        column = next((c for c in (rows[0].keys() if rows else []) if c and c.strip().lower() == 'text'), None)
        if column is None:
            raise ValueError('CSV file needs a column named "text".')
        raw = [(i + 2, r[column] or '') for i, r in enumerate(rows)]   # line 1 is the header
    else:
        raw = [(i + 1, line) for i, line in enumerate(content.splitlines()) if line.strip()]
    messages, skipped = [], []
    for line, text in raw:
        if len(messages) == max_messages:
            skipped.append(f'Stopped after {max_messages} messages.')
            break
        try:
            messages.append(validate_sms(text))
        except ValueError as error:
            skipped.append(f'Line {line}: {error}')
    if not messages:
        raise ValueError('No valid message found in the file.')
    return messages, skipped
