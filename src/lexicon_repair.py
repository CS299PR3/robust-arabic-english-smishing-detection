
from __future__ import annotations

import re
from typing import Iterable

from normalization import ZWSP, standard_normalization

_WORD = re.compile(r'[a-z]+|[ء-غف-ي]+')
_TAIL = re.compile(r'([a-z]+|[ء-غف-ي]+)$')
_HEAD = re.compile(r'^([a-z]+|[ء-غف-ي]+)')


def build_lexicon(training_text: Iterable[str]) -> frozenset[str]:
    return frozenset(w for s in training_text for w in _WORD.findall(standard_normalization(s)))


def _same_script(a: str, b: str) -> bool:
    return a.isascii() == b.isascii()


def lexicon_repair(text: str, lexicon: frozenset[str]) -> str:
    pieces = re.split(f'{ZWSP}+', standard_normalization(text))
    out = pieces[0]
    for piece in pieces[1:]:
        left, right = _TAIL.search(out), _HEAD.search(piece)
        if left and right and _same_script(left.group(), right.group()):
            out += ('' if left.group() + right.group() in lexicon else ' ') + piece
        else:
            out += ZWSP + piece
    return out
