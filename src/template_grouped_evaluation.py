import argparse, hashlib, json, platform, re
from pathlib import Path
import numpy as np
import pandas as pd
import sklearn, scipy, joblib
from sklearn.model_selection import train_test_split
from context_evaluation import build_model, CONDITIONS, SEED, THRESHOLD
from threadpoolctl import threadpool_limits, threadpool_info
from deterministic_features import POLICY, fit_model
from normalization import MODES, normalize_sms, RULES_VERSION
from url_presence_comparator import url_presence_comparator, metrics
ROOT = Path(__file__).resolve().parents[1]
MARKERS = re.compile(r'\[url\]|(?:https?|hxxps?)\s*:\s*//|www(?:\.|\[\.\])', re.I)
METHODS = (*MODES, 'URL-only literal', 'URL-marker')

def split_data(d, seed=SEED):
    assert {'text','label','source_id','pattern','URL','template_group_id'}.issubset(d)
    assert not d[['text','label','source_id','pattern','URL','template_group_id']].isna().any().any()
    assert d.label.isin([0,1]).all() and d.groupby('source_id').label.nunique().eq(1).all()
    assert d.groupby('source_id').template_group_id.nunique().eq(1).all()
    assert d.groupby('template_group_id').label.nunique().eq(1).all(), 'Mixed-label template groups require adjudication'
    key=d.text.str.casefold().str.replace(r'\s+',' ',regex=True).str.strip()
    assert key.ne('').all() and not key.duplicated().any()
    assert not d.duplicated(['source_id','pattern']).any()
    variants=d.groupby('source_id').pattern.nunique()
    assert variants.isin([7,8]).all() and variants.nunique()==1, 'Every source needs the same 7 or 8 variants'
    groups=d[['template_group_id','label']].drop_duplicates().sort_values('template_group_id')
    train,hold=train_test_split(groups,test_size=.5,random_state=seed,stratify=groups.label)
    val,test=train_test_split(hold,test_size=.6,random_state=seed,stratify=hold.label)
    ids=[set(x.template_group_id) for x in (train,val,test)]
    parts=[d[d.template_group_id.isin(x)].copy() for x in ids]
    assert len(pd.concat(parts))==len(d)
    for field in ('source_id','template_group_id'):
        sets=[set(p[field]) for p in parts]
        assert not (sets[0]&sets[1] or sets[0]&sets[2] or sets[1]&sets[2]), field
    return parts

def _evaluate(path,out,controls_path,feature_selection):
    d=pd.read_csv(path); tr,va,te=split_data(d)
    fit=tr[tr.pattern!='OBFUSCATION']; clean=te[te.pattern!='OBFUSCATION']; stored=te[te.pattern=='OBFUSCATION']
    cases={'All 8 patterns':(te,te.text),'Stored obfuscation':(stored,stored.text)}
    cases.update({name:(clean,clean.text.map(fn)) for name,fn in CONDITIONS.items()})
    controls=pd.read_csv(controls_path)
    assert len(controls)==14 and controls.test_id.is_unique and set(controls.label)=={0,1}
    out.mkdir(parents=True,exist_ok=True)
    names=('train','validation','test')
    manifest=pd.concat([p[['source_id','template_group_id','label']].drop_duplicates().assign(split=n) for n,p in zip(names,(tr,va,te))])
    manifest.sort_values('source_id').to_csv(out/'source_split.csv',index=False)
    manifest[['template_group_id','label','split']].drop_duplicates().sort_values('template_group_id').to_csv(out/'template_split.csv',index=False)
    summary=[]; raw=[]; subgroup=[]; coverage=[]; control_summary=[]; control_raw=[]; majority=[]; changed_summary=[]
    for name,part in [('all',d),*zip(names,(tr,va,te))]:
        for rule,pred in [('URL metadata',part.URL.astype(str).str.lower().eq('yes').astype(int)),('Literal URL',part.text.map(url_presence_comparator)),('URL marker',part.text.map(lambda s:int(bool(MARKERS.search(s)))) )]:
            coverage.append(dict(split=name,method=rule,**metrics(part.label,pred)))
    majority_label=int(fit.label.value_counts().idxmax())
    for cond,(part,text) in cases.items():
        majority.append(dict(condition=cond,majority_label=majority_label,**metrics(part.label,np.full(len(part),majority_label))))
    vocabulary_stats = {}
    for mode in METHODS:
        model=None
        if mode in MODES:
            training_text = fit.text.map(lambda s: normalize_sms(s, mode))
            if feature_selection == 'deterministic':
                model, vocabulary_stats[mode] = fit_model(training_text, fit.label, seed=SEED)
            else:
                model = build_model()
                model.fit(training_text, fit.label)
        def predict(text):
            if model is not None:
                normalized=text.map(lambda s:normalize_sms(s,mode)); scores=model.predict_proba(normalized)[:,list(model.classes_).index(1)]; pred=(scores>=THRESHOLD).astype(int)
            else:
                normalized=None; pred=text.map(url_presence_comparator if mode=='URL-only literal' else lambda s:int(bool(MARKERS.search(s)))).to_numpy(); scores=np.full(len(text),np.nan)
            return normalized,pred,scores
        for cond,(part,text) in cases.items():
            normalized,pred,scores=predict(text)
            changed=(text!=part.text).to_numpy(); y=part.label.to_numpy()
            is_controlled=cond in CONDITIONS
            exact=(normalized==part.text.map(lambda s:normalize_sms(s,mode))).to_numpy() if normalized is not None and is_controlled else None
            summary.append(dict(method=mode,condition=cond,changed=int(changed.sum()) if is_controlled else None,changed_legitimate=int((changed&(y==0)).sum()) if is_controlled else None,changed_phishing=int((changed&(y==1)).sum()) if is_controlled else None,exact_recovery_changed=int((changed&exact).sum()) if exact is not None else None,**metrics(y,pred)))
            if is_controlled and changed.any():
                changed_summary.append(dict(method=mode,condition=cond,**metrics(y[changed],pred[changed])))
            for j,(idx,r) in enumerate(part.iterrows()):
                raw.append(dict(method=mode,condition=cond,row_id=idx,source_id=r.source_id,template_group_id=r.template_group_id,pattern=r.pattern,label=int(y[j]),prediction=int(pred[j]),score=scores[j],changed=bool(changed[j]) if is_controlled else None,exact_recovery=bool(exact[j]) if exact is not None else None))
            if cond=='All 8 patterns':
                for pattern in sorted(part.pattern.unique()):
                    mask=part.pattern.eq(pattern).to_numpy(); subgroup.append(dict(method=mode,pattern=pattern,**metrics(y[mask],pred[mask])))
        _,pred,scores=predict(controls.text)
        control_summary.append(dict(method=mode,**metrics(controls.label,pred)))
        for j,r in enumerate(controls.itertuples()):
            control_raw.append(dict(method=mode,test_id=r.test_id,pattern=r.pattern,label=int(r.label),prediction=int(pred[j]),score=scores[j]))
    results=pd.DataFrame(summary)
    for name,rows in [('comparison',summary),('predictions',raw),('per_pattern',subgroup),('url_diagnostics',coverage),('multilingual_controls_summary',control_summary),('multilingual_controls_predictions',control_raw),('majority_baseline',majority),('changed_only_comparison',changed_summary)]:
        pd.DataFrame(rows).to_csv(out/(name+'.csv'),index=False)
    info=dict(dataset_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),controls_sha256=hashlib.sha256(controls_path.read_bytes()).hexdigest(),seed=SEED,threshold=THRESHOLD,rules_version=RULES_VERSION,split_unit='template_group_id',split_policy='50/20/30 by candidate template group, stratified by inherited group label; group ordering sorted; actual row proportions may differ',splits={n:{'rows':len(p),'sources':p.source_id.nunique(),'template_groups':p.template_group_id.nunique(),'label_0':int(p.label.eq(0).sum()),'label_1':int(p.label.eq(1).sum())} for n,p in zip(names,(tr,va,te))},training_clean_rows=len(fit),test_clean_rows=len(clean),test_stored_rows=len(stored),source_overlap=0,template_overlap=0,environment={'os':platform.platform(),'python':platform.python_version(),'pandas':pd.__version__,'sklearn':sklearn.__version__,'numpy':np.__version__,'scipy':scipy.__version__,'joblib':joblib.__version__},url_marker_regex=MARKERS.pattern,notes='Provisional inherited labels, no independent verification. Prior grouping is a text-similarity heuristic, not certified campaign independence. No tuning on validation/test. Stored obfuscation excluded from fitting. Synthetic controls remain separate. No URL visited. Scores uncalibrated. Exact recovery applies only to controlled perturbations relative to mode-normalized clean text.')
    info.update(feature_selection_policy=POLICY if feature_selection == 'deterministic' else 'legacy-sklearn-max-features',
                vocabulary_stats=vocabulary_stats, numeric_libraries=threadpool_info())
    (out/'run_info.json').write_text(json.dumps(info,indent=2),encoding='utf-8')
    print(json.dumps(info,indent=2)); print(results.pivot(index='condition',columns='method',values='accuracy').to_string()); print(results[results.condition=='All 8 patterns'][['method','accuracy','precision','recall','f1','fpr','tn','fp','fn','tp']].to_string(index=False));print('Raw predictions:',len(raw)); print('Synthetic controls:',len(control_raw))
def main(path, out, controls_path, feature_selection='deterministic'):
    if feature_selection not in ('deterministic', 'legacy'):
        raise ValueError('Unknown feature-selection policy')
    if not __debug__:
        raise RuntimeError('Do not disable validation with Python -O')
    out = Path(out)
    if out.exists() and any(out.iterdir()):
        raise FileExistsError(f'Output folder is not empty: {out}. Choose a new --out to preserve prior evidence.')
    with threadpool_limits(limits=1 if feature_selection == 'deterministic' else None):
        return _evaluate(path, out, controls_path, feature_selection)

if __name__ == '__main__':
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--data', type=Path, default=ROOT/'data/private/Arabic_SMS_8_Patterns_provisional_pilot.csv')
    p.add_argument('--out', type=Path, help='New or empty directory; existing results are never overwritten')
    p.add_argument('--feature-selection', choices=('deterministic', 'legacy'), default='deterministic')
    p.add_argument('--controls', type=Path, default=ROOT/'tests/multilingual_controls.csv')
    a = p.parse_args()
    out = a.out or ROOT/'results'/('template_grouped_' + a.feature_selection)
    main(a.data, out, a.controls, a.feature_selection)
