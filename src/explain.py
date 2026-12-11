"""Small display helpers for the app: which words moved the score, and what a step changed.

Nothing here changes a score. `top_words` reads the weights of the trained TF-IDF +
logistic regression pipeline; `char_diff` compares two versions of a message.
"""
from difflib import SequenceMatcher


def top_words(model, normalized_text: str, k: int = 6) -> list[dict]:
    """Return the k terms of this message with the largest effect on the smishing score.

    Each term's effect is its TF-IDF value times its logistic regression weight, signed so
    that a positive effect pushes toward smishing (class 1). The effects plus the model's
    intercept add up to its decision value for the message.
    """
    vectorizer, regression = model.named_steps['tfidf'], model.named_steps['logreg']
    weights = regression.coef_[0] if list(regression.classes_).index(1) == 1 else -regression.coef_[0]
    row = vectorizer.transform([normalized_text]).tocoo()
    terms = vectorizer.get_feature_names_out()
    effects = [dict(term=str(terms[j]), effect=float(v * weights[j])) for j, v in zip(row.col, row.data)]
    return sorted(effects, key=lambda e: abs(e['effect']), reverse=True)[:k]


def char_diff(before: str, after: str) -> list[tuple[str, str]]:
    """Split the change from `before` to `after` into ('same' | 'removed' | 'added', text) pieces."""
    pieces = []
    for op, a1, a2, b1, b2 in SequenceMatcher(None, before, after, autojunk=False).get_opcodes():
        if op == 'equal':
            pieces.append(('same', before[a1:a2]))
            continue
        if a2 > a1:
            pieces.append(('removed', before[a1:a2]))
        if b2 > b1:
            pieces.append(('added', after[b1:b2]))
    return pieces


def defang(url: str) -> str:
    """Write a link so it cannot be clicked or pasted by mistake: hxxps://example[.]com."""
    text = url.replace('[.]', '.')
    text = 'hxxp' + text[4:] if text.lower().startswith('http') else text
    return text.replace('.', '[.]')
