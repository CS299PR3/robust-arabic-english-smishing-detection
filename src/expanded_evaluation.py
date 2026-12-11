"""Separate expanded-dataset pilot; never overwrite the original pilot experiment."""
import argparse, hashlib, json, platform, re
from pathlib import Path
import numpy as np
import pandas as pd
import sklearn
from sklearn.model_selection import train_test_split
from context_evaluation import build_model, CONDITIONS, SEED, THRESHOLD
from threadpoolctl import threadpool_limits, threadpool_info
from deterministic_features import POLICY, fit_model
from normalization import MODES, normalize_sms
from url_presence_comparator import url_presence_comparator, metrics

ROOT = Path(__file__).resolve().parents[1]
MARKERS = re.compile(r'\[url\]|(?:https?|hxxps?)\s*:\s*//|www(?:\.|\[\.\])', re.I)

def _evaluate(path, out, feature_selection):
    d = pd.read_csv(path)
    assert {'text','label','source_id','pattern','URL'}.issubset(d.columns)
    assert not d[['text','label','source_id','pattern','URL']].isna().any().any()
    assert d.label.isin([0,1]).all()
    assert d.groupby('source_id').label.nunique().eq(1).all()
    key = d.text.str.casefold().str.replace(r'\s+', ' ', regex=True).str.strip()
    assert not key.duplicated().any() and key.ne('').all(), 'Duplicate or blank text requires review'
    assert not d.duplicated(['source_id','pattern']).any()
    groups = d[['source_id','label']].drop_duplicates()
    train, hold = train_test_split(groups, test_size=.5, random_state=SEED, stratify=groups.label)
    val, test = train_test_split(hold, test_size=.6, random_state=SEED, stratify=hold.label)
    ids = [set(g.source_id) for g in (train,val,test)]
    assert not (ids[0]&ids[1] or ids[0]&ids[2] or ids[1]&ids[2])
    tr,va,te = [d[d.source_id.isin(i)].copy() for i in ids]
    fit = tr[tr.pattern!='OBFUSCATION']; clean = te[te.pattern!='OBFUSCATION']; stored = te[te.pattern=='OBFUSCATION']
    cases = {'All 8 patterns': (te,te.text), 'Stored obfuscation': (stored,stored.text)}
    cases.update({name:(clean,clean.text.map(fn)) for name,fn in CONDITIONS.items()})
    out.mkdir(parents=True,exist_ok=True)
    pd.concat([g.assign(split=s) for g,s in zip((train,val,test),('train','validation','test'))]).to_csv(out/'source_split.csv',index=False)
    summary=[]; raw=[]; subgroup=[]; coverage=[]
    for name,part in [('all',d),('train',tr),('validation',va),('test',te)]:
        for rule,pred in [('URL metadata',part.URL.astype(str).str.lower().eq('yes').astype(int)),('Literal URL',part.text.map(url_presence_comparator)),('URL marker',part.text.map(lambda s:int(bool(MARKERS.search(s)))))]:
            coverage.append(dict(split=name,method=rule,**metrics(part.label,pred)))
    vocabulary_stats = {}
    for mode in (*MODES,'URL-only literal','URL-marker'):
        model=None
        if mode in MODES:
            training_text = fit.text.map(lambda s: normalize_sms(s, mode))
            if feature_selection == 'deterministic':
                model, vocabulary_stats[mode] = fit_model(training_text, fit.label, seed=SEED)
            else:
                model = build_model()
                model.fit(training_text, fit.label)
        for cond,(part,text) in cases.items():
            if model is not None:
                normalized=text.map(lambda s:normalize_sms(s,mode)); scores=model.predict_proba(normalized)[:,list(model.classes_).index(1)]; pred=(scores>=THRESHOLD).astype(int)
            else:
                pred=text.map(url_presence_comparator if mode=='URL-only literal' else lambda s:int(bool(MARKERS.search(s)))).to_numpy(); scores=np.full(len(part),np.nan)
            summary.append(dict(method=mode,condition=cond,changed=int((text!=part.text).sum()),**metrics(part.label,pred)))
            for j,(idx,r) in enumerate(part.iterrows()):
                raw.append(dict(method=mode,condition=cond,row_id=idx,source_id=r.source_id,pattern=r.pattern,label=int(r.label),prediction=int(pred[j]),score=scores[j]))
            if cond=='All 8 patterns':
                for pattern in part.pattern.unique():
                    mask=part.pattern.eq(pattern).to_numpy(); subgroup.append(dict(method=mode,pattern=pattern,**metrics(part.label[mask],pred[mask])))
    results=pd.DataFrame(summary)
    results.to_csv(out/'comparison.csv',index=False);pd.DataFrame(raw).to_csv(out/'predictions.csv',index=False);pd.DataFrame(subgroup).to_csv(out/'per_pattern.csv',index=False);pd.DataFrame(coverage).to_csv(out/'url_diagnostics.csv',index=False)
    info=dict(dataset_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),seed=SEED,threshold=THRESHOLD,splits={n:{'rows':len(p),'sources':p.source_id.nunique()} for n,p in zip(('train','validation','test'),(tr,va,te))},training_clean_rows=len(fit),test_clean_rows=len(clean),test_stored_rows=len(stored),source_overlap=0,environment={'os':platform.platform(),'python':platform.python_version(),'pandas':pd.__version__,'sklearn':sklearn.__version__},url_marker_regex=MARKERS.pattern,notes='Retrospective expanded dataset. Provenance and labels not independently verified. Stored obfuscation excluded from fitting; controlled perturbations applied to seven non-OBFUSCATION patterns only. No links visited. URL metadata used for diagnosis only.')
    info.update(feature_selection_policy=POLICY if feature_selection == 'deterministic' else 'legacy-sklearn-max-features',
                vocabulary_stats=vocabulary_stats, numeric_libraries=threadpool_info())
    (out/'run_info.json').write_text(json.dumps(info,indent=2),encoding='utf-8')
    print(json.dumps(info,indent=2));print(results.pivot(index='condition',columns='method',values='accuracy').to_string()); print(results[results.condition=='All 8 patterns'][['method','accuracy','precision','recall','f1','fpr','tn','fp','fn','tp']].to_string(index=False));print('Saved',out)
def main(path, out, feature_selection='deterministic'):
    if feature_selection not in ('deterministic', 'legacy'):
        raise ValueError('Unknown feature-selection policy')
    if not __debug__:
        raise RuntimeError('Do not disable validation with Python -O')
    out = Path(out)
    if out.exists() and any(out.iterdir()):
        raise FileExistsError(f'Output folder is not empty: {out}. Choose a new --out to preserve prior evidence.')
    with threadpool_limits(limits=1 if feature_selection == 'deterministic' else None):
        return _evaluate(path, out, feature_selection)

if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--data', type=Path, default=ROOT/'data/private/Arabic_SMS_8_Patterns.csv')
    p.add_argument('--out', type=Path, help='New or empty directory; existing results are never overwritten')
    p.add_argument('--feature-selection', choices=('deterministic', 'legacy'), default='deterministic')
    a = p.parse_args()
    out = a.out or ROOT/'results'/('expanded_' + a.feature_selection)
    main(a.data, out, a.feature_selection)
