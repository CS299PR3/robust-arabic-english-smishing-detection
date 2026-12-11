"""Diagnostic URL-only reference for the initial pilot; not a fraud detector.
Run from the project root: python src/url_presence_comparator.py
No URL is opened. No message text or URL is written to outputs.
"""
import argparse
import hashlib
import json
import platform
import re
from pathlib import Path

import pandas as pd
import sklearn
from sklearn.metrics import (accuracy_score, confusion_matrix, f1_score,
                             precision_score, recall_score)
from context_evaluation import load_split, CONDITIONS, SEED

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data/private/apg_seven_patterns_140rows_features.csv'
OUT = ROOT / 'results/url_comparator'
CONTROLS = ROOT / 'tests/multilingual_controls.csv'
RULE = r'https?://\S+|www\.\S+'
URL_RE = re.compile(RULE, re.IGNORECASE)


def url_presence_comparator(text):
    """1 if a literal http(s):// or www. pattern is present; otherwise 0."""
    if not isinstance(text, str):
        raise TypeError('SMS must be a string')
    return int(bool(URL_RE.search(text)))


def metrics(y, pred):
    tn, fp, fn, tp = map(int, confusion_matrix(y, pred, labels=[0, 1]).ravel())
    return dict(n=len(y), accuracy=accuracy_score(y, pred),
                precision=precision_score(y, pred, zero_division=0),
                recall=recall_score(y, pred, zero_division=0),
                f1=f1_score(y, pred, zero_division=0),
                fpr=fp/(fp+tn) if fp+tn else None,
                fnr=fn/(fn+tp) if fn+tp else None,
                tn=tn, fp=fp, fn=fn, tp=tp)


def evaluate(data, out, controls):
    out.mkdir(parents=True, exist_ok=True)
    train, val, test, manifest = load_split(data)
    summary, raw, coverage = [], [], []
    # Diagnostic class/URL association, not training.
    for name, frame in [('train', train), ('validation', val), ('test', test),
                        ('all', pd.concat([train, val, test]))]:
        present = frame.text.map(url_presence_comparator)
        for label in (0, 1):
            for url in (0, 1):
                coverage.append(dict(split=name, label=label, url_present=url,
                                     count=int(((frame.label == label) & (present == url)).sum())))
    for condition, transform in CONDITIONS.items():
        changed = test.text.map(transform)
        pred = changed.map(url_presence_comparator)
        summary.append(dict(method='URL-only', condition=condition,
                            changed=int((changed != test.text).sum()),
                            **metrics(test.label, pred)))
        for row_id, row in test.iterrows():
            raw.append(dict(condition=condition, row_id=row_id,
                            source_id=row.source_id, pattern=row['pattern'],
                            label=int(row.label), prediction=int(pred.loc[row_id]),
                            url_present=int(pred.loc[row_id])))
    table = pd.DataFrame(summary)
    table.to_csv(out/'url_comparator_summary.csv', index=False)
    pd.DataFrame(raw).to_csv(out/'url_comparator_predictions.csv', index=False)
    pd.DataFrame(coverage).to_csv(out/'url_label_distribution.csv', index=False)
    manifest.to_csv(out/'source_split.csv', index=False)
    info = dict(rule=RULE, regex_flags='IGNORECASE', seed=SEED,
                threshold=None, trained=False, source_overlap=0,
                dataset_sha256=hashlib.sha256(data.read_bytes()).hexdigest(),
                split_rows={'train':len(train), 'validation':len(val), 'test':len(test)},
                environment={'os':platform.platform(),'python':platform.python_version(),
                             'pandas':pd.__version__,'scikit_learn':sklearn.__version__},
                limitation='Literal URL markers only; no bare domains, link verification, or reliable obfuscated URL detection. Not a deployable fraud detector.')
    print('=== URL-PRESENCE COMPARATOR (no training) ===')
    print('Train / validation / test:', len(train), len(val), len(test))
    print('Dataset SHA-256:', info['dataset_sha256'])
    print(table.to_string(index=False, float_format=lambda v: f'{v:.4f}'))
    if controls is not None and controls.is_file():
        c = pd.read_csv(controls)
        if not {'test_id','pattern','text','label'}.issubset(c.columns):
            raise ValueError('Controls require test_id, pattern, text, label')
        if c.text.isna().any() or c.text.astype(str).str.strip().eq('').any():
            raise ValueError('Empty control text')
        if not c.label.isin([0,1]).all() or set(c.label) != {0,1}:
            raise ValueError('Controls require binary labels and both classes')
        pred = c.text.map(url_presence_comparator)
        m = metrics(c.label,pred)
        pd.DataFrame([m]).to_csv(out/'url_controls_summary.csv',index=False)
        c[['test_id','pattern','label']].assign(prediction=pred).to_csv(
            out/'url_controls_predictions.csv',index=False)
        info['controls_sha256'] = hashlib.sha256(controls.read_bytes()).hexdigest()
        print('\n=== EXISTING MULTILINGUAL CONTROLS (diagnostic only) ===')
        print(pd.DataFrame([m]).to_string(index=False,float_format=lambda v:f'{v:.4f}'))
    else:
        print('Optional multilingual controls not found; skipped.')
    (out/'run_info.json').write_text(json.dumps(info,indent=2),encoding='utf-8')
    print('\nSaved:',out)


if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--data',type=Path,default=DATA)
    p.add_argument('--out',type=Path,default=OUT)
    p.add_argument('--controls',type=Path,default=CONTROLS)
    a = p.parse_args()
    evaluate(a.data,a.out,a.controls)
