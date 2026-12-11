"""Compare integrated result files with the frozen deterministic Linux diagnostic.
No SMS, vocabulary terms or individual prediction rows are printed.
Optional restricted NPZ enables numerical equivalence checks (absolute tolerance 1e-8).
"""
import argparse
import hashlib
import json
import math
from pathlib import Path
import sys
import numpy as np
import pandas as pd
ROOT=Path(__file__).resolve().parent

def digest(b): return hashlib.sha256(b).hexdigest()
def signature(path):
    d=pd.read_csv(path).drop(columns=['score'],errors='ignore'); cols=sorted(d.columns)
    rows=[tuple('' if pd.isna(v) else format(v,'.12g') if isinstance(v,float) else str(v) for v in r) for r in d[cols].itertuples(index=False,name=None)]
    return dict(rows=len(rows),sha256=digest(json.dumps([cols,sorted(rows)],ensure_ascii=False,separators=(',',':'),sort_keys=True).encode('utf-8')))

def verify(expanded, template, score_reference=None):
    ref=json.loads((ROOT/'evidence/deterministic_features/reference.json').read_text(encoding='utf8'))
    checks={}; numerical={}; score_arrays={}
    for kind,out in [('expanded',expanded),('template',template)]:
        prior=ref['datasets'][kind]
        info=json.loads((out/'run_info.json').read_text(encoding='utf8'))
        checks[kind+'.dataset']=info['dataset_sha256']==ref['data_sha256'][kind]
        checks[kind+'.policy']=info.get('feature_selection_policy')==ref['policy']
        checks[kind+'.vocabulary']=info.get('vocabulary_stats')==prior['stable_vocabularies']
        checks[kind+'.partitions']={k:info[k] for k in ('splits','seed','threshold','source_overlap')}==prior['partition_info']
        if kind=='template': checks[kind+'.controls_hash']=info['controls_sha256']==ref['data_sha256']['controls']
        for name,sig in prior['stable_signatures'].items(): checks[kind+'.'+name]=signature(out/name)==sig
        for name,keys in [('predictions',['method','condition','row_id'])]+([('multilingual_controls_predictions',['method','test_id'])] if kind=='template' else []):
            d=pd.read_csv(out/(name+'.csv')).sort_values(keys)
            m=d.method.str.startswith('E'); scores=d.loc[m,'score']; key=kind+'__'+name
            checks[key+'.valid_scores']=bool(not d.duplicated(keys).any() and scores.between(0,1).all() and (scores.ge(info['threshold']).astype(int)==d.loc[m,'prediction']).all() and d.loc[~m,'score'].isna().all())
            score_arrays[key]=scores.to_numpy(dtype=np.float64)
    if score_reference is not None:
        checks['score_reference_sha256']=digest(score_reference.read_bytes())==ref['score_reference_sha256']
        with np.load(score_reference,allow_pickle=False) as archive:
            for key,actual in score_arrays.items():
                expected=archive[key]; matched=actual.shape==expected.shape
                delta=float(np.max(np.abs(actual-expected))) if matched else None
                passed=bool(matched and math.isfinite(delta) and delta<=ref['score_absolute_tolerance'])
                numerical[key]={'rows':len(actual),'max_absolute_difference':delta,'within_tolerance':passed}
                checks[key+'.numerical']=passed
    return {'checks':checks,'passed':sum(checks.values()),'total':len(checks),'all_match':all(checks.values()),'numerical_reference_used':score_reference is not None,'numerical':numerical}

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--expanded',type=Path,default=ROOT/'results/expanded_deterministic')
    p.add_argument('--template',type=Path,default=ROOT/'results/template_grouped_deterministic')
    p.add_argument('--score-reference',type=Path,help='Authorized Linux numerical reference; omit for classification-only comparison')
    p.add_argument('--report',type=Path,help='New verification JSON file')
    a=p.parse_args(); result=verify(a.expanded,a.template,a.score_reference)
    print(json.dumps(result,indent=2))
    if a.report:
        a.report.parent.mkdir(parents=True,exist_ok=True)
        with a.report.open('x',encoding='utf8') as f: json.dump(result,f,indent=2)
    print('PASS' if result['all_match'] else 'REVIEW', '- numerical and classification comparison' if result['numerical_reference_used'] else '- classification/metadata only')
    sys.exit(0 if result['all_match'] else 1)
