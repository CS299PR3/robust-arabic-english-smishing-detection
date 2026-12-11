"""Verify archived metrics and split integrity without fitting or accessing SMS."""
import argparse, math
from pathlib import Path
import pandas as pd

def check(summary, raw, keys):
    assert not summary.duplicated(keys).any()
    groups=raw.groupby(keys[0] if len(keys)==1 else keys,dropna=False)
    assert len(summary)==groups.ngroups
    for _,s in summary.iterrows():
        k=tuple(s[x] for x in keys); k=k[0] if len(k)==1 else k
        g=groups.get_group(k)
        y,p=g.label,g.prediction
        assert y.isin([0,1]).all() and p.isin([0,1]).all()
        tn=int(((y==0)&(p==0)).sum());fp=int(((y==0)&(p==1)).sum());fn=int(((y==1)&(p==0)).sum());tp=int(((y==1)&(p==1)).sum())
        div=lambda a,b:a/b if b else 0
        m=dict(n=len(g),tn=tn,fp=fp,fn=fn,tp=tp,accuracy=div(tn+tp,len(g)),precision=div(tp,tp+fp),recall=div(tp,tp+fn),f1=div(2*tp,2*tp+fp+fn),fpr=div(fp,fp+tn),fnr=div(fn,fn+tp))
        for key,v in m.items():
            if key=='fpr' and fp+tn==0 or key=='fnr' and fn+tp==0:
                assert pd.isna(s[key]);continue
            assert math.isclose(float(s[key]),v,abs_tol=1e-12), (k,key,s[key],v)
        if 'changed' in s and pd.notna(s.changed):
            mask=g.changed.eq(True);assert int(mask.sum())==int(s.changed)
            assert int((mask&(y==0)).sum())==int(s.changed_legitimate)
            assert int((mask&(y==1)).sum())==int(s.changed_phishing)
            if pd.notna(s.exact_recovery_changed):assert int((mask&g.exact_recovery.eq(True)).sum())==int(s.exact_recovery_changed)
    return len(summary)

def main(p):
    raw=pd.read_csv(p/'predictions.csv'); m=pd.read_csv(p/'source_split.csv'); t=pd.read_csv(p/'template_split.csv')
    assert not m.source_id.duplicated().any() and not t.template_group_id.duplicated().any()
    assert m.groupby('template_group_id').split.nunique().eq(1).all()
    assert set(m[['template_group_id','label','split']].itertuples(index=False,name=None))==set(t.itertuples(index=False,name=None))
    assert not raw.duplicated(['method','condition','row_id']).any()
    z=raw.merge(m,on=['source_id','template_group_id','label'],how='left',validate='many_to_one');assert z.split.eq('test').all()
    assert set(raw.source_id)==set(m.loc[m.split=='test','source_id'])
    for _,g in raw.groupby('condition'):
        sets=[set(x.row_id) for _,x in g.groupby('method')]; assert len(sets)==7 and all(s==sets[0] for s in sets)
    print('Source and template partition integrity: PASS')
    print('Pilot comparisons:',check(pd.read_csv(p/'comparison.csv'),raw,['method','condition']))
    print('Per-pattern comparisons:',check(pd.read_csv(p/'per_pattern.csv'),raw[raw.condition=='All 8 patterns'],['method','pattern']))
    print('Changed-only comparisons:',check(pd.read_csv(p/'changed_only_comparison.csv'),raw[raw.changed.eq(True)],['method','condition']))
    c=pd.read_csv(p/'multilingual_controls_predictions.csv')
    assert not c.duplicated(['method','test_id']).any()
    print('Multilingual control comparisons:',check(pd.read_csv(p/'multilingual_controls_summary.csv'),c,['method']))
    print('Pilot prediction rows:',len(raw),'Control prediction rows:',len(c))
    print('PASS: recorded metrics recomputed from raw predictions; not independent label or model verification.')
if __name__=='__main__':
    a=argparse.ArgumentParser();a.add_argument('--out',type=Path,default=Path(__file__).resolve().parent/'results/template_grouped_deterministic');main(a.parse_args().out)
