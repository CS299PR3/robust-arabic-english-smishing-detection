"""Train and evaluate E1/E2/E2+/E2++/E3 with the original A3 split.
No SMS text is written to result CSVs. No links are visited.
"""
import argparse
import hashlib
import json
import platform
import re
import time
from pathlib import Path
import joblib
import numpy as np
import pandas as pd
import sklearn
import scipy
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score, confusion_matrix
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from normalization import MODES, RULES_VERSION, ZWSP, normalize_sms

ROOT = Path(__file__).resolve().parents[1]
DATA = ROOT / 'data/private/apg_seven_patterns_140rows_features.csv'
OUT = ROOT / 'results/context_normalization'
SEED = 42
THRESHOLD = 0.5


def load_split(path):
    # Match src/baseline.py exactly for cleaning and source-group split.
    df = pd.read_csv(path)
    df.columns = df.columns.str.strip().str.lower()
    df['label'] = df['label'].astype('string').str.strip().str.lower().map(
        {'ham':0, '0':0, '0.0':0, 'smishing':1, '1':1, '1.0':1})
    df = df.dropna(subset=['label', 'source_id']).copy()
    df['label'] = df.label.astype(int)
    df['text'] = df.text.fillna('').astype(str).str.strip()
    df = df[df.text != ''].copy()
    df['key'] = df.text.map(lambda x: re.sub(r'\s+', ' ', x.casefold()).strip())
    df = df[df.groupby('key').label.transform('nunique') == 1].drop_duplicates('key')
    assert df.groupby('source_id').label.nunique().eq(1).all()
    groups = df[['source_id','label']].drop_duplicates()
    train, hold = train_test_split(groups, test_size=10, random_state=SEED, stratify=groups.label)
    val, test = train_test_split(hold, test_size=6, random_state=SEED, stratify=hold.label)
    ids = [set(g.source_id) for g in (train,val,test)]
    assert not (ids[0]&ids[1] or ids[0]&ids[2] or ids[1]&ids[2])
    assert set.union(*ids) == set(df.source_id)
    parts = [df[df.source_id.isin(g.source_id)].copy() for g in (train,val,test)]
    manifest = pd.concat([g.assign(split=n) for g,n in zip((train,val,test),('train','validation','test'))])
    return (*parts, manifest)


def build_model():
    return Pipeline([
        ('tfidf', TfidfVectorizer(ngram_range=(1,2), max_features=10000, lowercase=True)),
        ('logreg', LogisticRegression(max_iter=1000, C=1.0, random_state=SEED,
                                     solver='lbfgs', class_weight='balanced'))])


# Predetermined, class-independent controlled formatting tests; no score-guided choices.
AR = r'[\u0621-\u063a\u0641-\u064a]'
LAT = r'[A-Za-z]'
CONDITIONS = {
    'Clean': lambda s: s,
    'Within word': lambda s: re.sub(r'(?<='+LAT+r')(?='+LAT+r')|(?<='+AR+r')(?='+AR+r')', ZWSP, s, count=1),
    'Number boundary': lambda s: re.sub(r'(?<=\w) +(?=\d)|(?<=\d) +(?=\w)', ZWSP, s),
    'Arabic-English boundary': lambda s: re.sub(r'(?<='+LAT+r') +(?='+AR+r')|(?<='+AR+r') +(?='+LAT+r')', ZWSP, s),
    'Word boundary': lambda s: re.sub(r'(?<='+LAT+r') +(?='+LAT+r')|(?<='+AR+r') +(?='+AR+r')', ZWSP, s),
}


def evaluate(data_path, out):
    out.mkdir(parents=True, exist_ok=True)
    tr, va, te, manifest = load_split(data_path)
    print('Train / validation / test:', len(tr), len(va), len(te))
    print('Source overlap: 0; seed:', SEED, '; threshold:', THRESHOLD)
    manifest.to_csv(out/'source_split.csv', index=False)
    y = te.label.to_numpy()
    summary, details, timing = [], [], {}
    for mode in MODES:
        model = build_model()
        start = time.perf_counter()
        model.fit(tr.text.map(lambda s: normalize_sms(s, mode)), tr.label)
        timing[mode] = time.perf_counter()-start
        joblib.dump(model, out / ('model_' + {'E2+':'E2_delete','E2++':'E2_space'}.get(mode,mode) + '.joblib'))
        idx = list(model.classes_).index(1)
        clean = te.text.map(lambda s: normalize_sms(s, mode))
        for condition, transform in CONDITIONS.items():
            altered = te.text.map(transform)
            normalized = altered.map(lambda s: normalize_sms(s, mode))
            changed = (altered != te.text).to_numpy()
            exact = (normalized == clean).to_numpy()
            scores = model.predict_proba(normalized)[:,idx]
            pred = (scores >= THRESHOLD).astype(int)
            tn, fp, fn, tp = confusion_matrix(y, pred, labels=[0,1]).ravel()
            summary.append(dict(method=mode, condition=condition, n=len(y), changed=int(changed.sum()),
                changed_legitimate=int((changed&(y==0)).sum()), changed_phishing=int((changed&(y==1)).sum()),
                exact_recovery_changed=int((changed&exact).sum()), accuracy=accuracy_score(y,pred),
                precision=precision_score(y,pred,zero_division=0), recall=recall_score(y,pred,zero_division=0),
                f1=f1_score(y,pred,zero_division=0), fpr=fp/(fp+tn), fnr=fn/(fn+tp),
                tn=tn,fp=fp,fn=fn,tp=tp))
            for j, (row_id, row) in enumerate(te.iterrows()):
                details.append(dict(method=mode,condition=condition,row_id=row_id,source_id=row.source_id,
                    pattern=row['pattern'],label=int(y[j]),prediction=int(pred[j]),score=float(scores[j]),
                    changed=bool(changed[j]),exact_recovery=bool(exact[j])))
    result = pd.DataFrame(summary)
    result.to_csv(out/'normalization_comparison.csv', index=False)
    pd.DataFrame(details).to_csv(out/'predictions.csv', index=False)
    metadata = dict(dataset_sha256=hashlib.sha256(data_path.read_bytes()).hexdigest(),
        rules_version=RULES_VERSION, seed=SEED, threshold=THRESHOLD, source_overlap=0,
        splits={k:{'rows':len(d),'sources':int(d.source_id.nunique())} for k,d in zip(('train','validation','test'),(tr,va,te))},
        configuration={'analyzer':'word','ngram_range':[1,2],'max_features':10000,'lowercase':True,
                       'solver':'lbfgs','C':1.0,'max_iter':1000,'class_weight':'balanced'},
        environment={'os':platform.platform(),'python':platform.python_version(),'scikit-learn':sklearn.__version__,
                     'pandas':pd.__version__,'numpy':np.__version__,'scipy':scipy.__version__,'joblib':joblib.__version__},
        training_seconds=timing, notes='Retrospective pilot; six test source records. Exact recovery is against clean text normalized by the same method. Not an independent real-world evaluation.')
    (out/'run_info.json').write_text(json.dumps(metadata,indent=2),encoding='utf-8')
    print(result[['method','condition','changed','accuracy','precision','recall','f1','fpr','tn','fp','fn','tp']].to_string(index=False,float_format=lambda x:f'{x:.4f}'))
    print('Saved:', out)


def demo(text, out):
    if not text.strip() or len(text)>4096:
        raise ValueError('Enter a nonempty SMS (max 4096 characters).')
    for mode in ('E1','E2','E2+','E2++','E3'):
        path = out / ('model_' + {'E2+':'E2_delete','E2++':'E2_space'}.get(mode,mode) + '.joblib')
        model = joblib.load(path)  # trusted locally trained model only
        normalized = normalize_sms(text, mode)
        score = float(model.predict_proba([normalized])[0,list(model.classes_).index(1)])
        print(f'{mode}: {normalized.replace(ZWSP, "[ZWSP]")} | label={int(score>=THRESHOLD)} | score={score:.4f}')
    print('Scores are uncalibrated. Text classification cannot authenticate senders or URLs.')


if __name__ == '__main__':
    p = argparse.ArgumentParser()
    p.add_argument('--data', type=Path, default=DATA)
    p.add_argument('--out', type=Path, default=OUT)
    p.add_argument('--demo', action='store_true', help='Classify a pasted SMS using locally trained models')
    args = p.parse_args()
    if args.demo:
        demo(input('SMS: '), args.out)
    else:
        evaluate(args.data, args.out)
