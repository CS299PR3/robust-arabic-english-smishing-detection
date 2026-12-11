"""Training-only deterministic TF-IDF vocabulary and balanced classifier."""
from collections import Counter
import hashlib
import json
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline

POLICY = 'frequency-descending-unicode-ascending-v1'
PARAMS = dict(ngram_range=(1, 2), lowercase=True)
MAX_FEATURES = 10000

def choose(counts, cap=MAX_FEATURES):
    """Rank by descending total training frequency, then ascending Unicode."""
    if not counts or cap < 1:
        raise ValueError('Nonempty training vocabulary and positive cap required')
    ranked = sorted(counts, key=lambda term: (-counts[term], term))[:cap]
    return {term: i for i, term in enumerate(sorted(ranked))}

def vocabulary(text, cap=MAX_FEATURES):
    analyze = TfidfVectorizer(**PARAMS).build_analyzer()
    counts = Counter(term for sentence in text for term in analyze(sentence))
    selected = choose(counts, cap)
    cutoff = min(counts[term] for term in selected)
    above = sum(n > cutoff for n in counts.values())
    tied = sum(n == cutoff for n in counts.values())
    ordered = sorted(selected.items(), key=lambda pair: pair[1])
    fingerprint = hashlib.sha256(json.dumps(ordered, ensure_ascii=False, separators=(',', ':'), sort_keys=True).encode('utf-8')).hexdigest()
    return selected, dict(candidate_features=len(counts), selected_features=len(selected), cutoff_frequency=cutoff,
                          above_cutoff=above, tied_at_cutoff=tied, selected_at_cutoff=len(selected)-above,
                          ordered_vocabulary_sha256=fingerprint)

def fit_model(text, labels, seed=42):
    """Fit only from supplied training text; return pipeline and diagnostics."""
    text = list(text)
    selected, stats = vocabulary(text)
    pipeline = Pipeline([
        ('tfidf', TfidfVectorizer(**PARAMS, vocabulary=selected)),
        ('logreg', LogisticRegression(max_iter=1000, C=1.0, random_state=seed,
                                      solver='lbfgs', class_weight='balanced')),
    ])
    pipeline.fit(text, labels)
    return pipeline, stats
