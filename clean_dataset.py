"""Conservative source-level cleaning; no automatic ground-truth relabeling.
Run with --data and --out. Optional --flags reuses previously reviewed similarity flags.
Outputs containing text/source identifiers must remain private.
"""
import argparse, hashlib, json, re, unicodedata
from pathlib import Path
import pandas as pd
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

AMBIGUOUS={'promotion','subscription','donation','payment','social_contact','survey'}
THRESHOLD=.80

def screening_key(text):
    text=unicodedata.normalize('NFKC',text).casefold()
    text=re.sub(r'[\u064b-\u065f\u0670\u0640\u200b-\u200d\ufeff]','',text)
    text=text.translate(str.maketrans({'أ':'ا','إ':'ا','آ':'ا','ٱ':'ا','ی':'ي','ى':'ي','ک':'ك'}))
    text=re.sub(r'(?:https?|hxxps?)\s*:\s*//\S+|www\.\S+|\S*\[\.\]\S+|\[url\]', ' URLTOKEN ', text, flags=re.I)
    text=re.sub(r'\[(?:phone(?:_number)?|email|otp)\]', ' SECTOKEN ',text,flags=re.I)
    text=re.sub(r'\d+', ' NUMTOKEN ',text)
    text=re.sub(r'[^\w\s]', ' ',text)
    return ' '.join(text.split())

def run(path,out,flags=None,prefix='Arabic_SMS_8_Patterns'):
    d=pd.read_csv(path); required={'text','label','source_id','attack_type','pattern','URL','EMAIL','PHONE'}
    assert required.issubset(d.columns)
    assert not d[list(required)].isna().any().any()
    assert d.label.isin([0,1]).all()
    assert d.text.str.strip().ne('').all()
    assert not d.duplicated(['source_id','pattern']).any()
    assert d.groupby('source_id').label.nunique().eq(1).all()
    assert d.groupby('source_id').attack_type.nunique().eq(1).all()
    sizes=d.groupby('source_id').size()
    assert sizes.isin([7,8]).all() and sizes.nunique()==1, 'Every source needs the same 7 or 8 language variants'
    assert not d.text.str.casefold().str.replace(r'\s+',' ',regex=True).str.strip().duplicated().any()
    o=d[d.pattern.eq('ORIGINAL')].sort_values('source_id').reset_index(drop=True)
    assert len(o)==d.source_id.nunique()
    ids=o.source_id.tolist(); parent={s:s for s in ids}
    def root(s):
        while parent[s]!=s:
            parent[s]=parent[parent[s]];s=parent[s]
        return s
    def union(a,b):
        a,b=root(a),root(b)
        if a!=b: parent[max(a,b)]=min(a,b)
    X=TfidfVectorizer(analyzer='char',ngram_range=(3,5),lowercase=False).fit_transform(o.text.map(screening_key))
    sim=cosine_similarity(X); edges={}
    for i,a in enumerate(ids):
        for j in range(i+1,len(ids)):
            if sim[i,j]>=THRESHOLD:
                b=ids[j]; union(a,b);edges[a,b]={'screen_similarity':float(sim[i,j]),'previous_similarity':None}
    if flags:
        for r in pd.read_csv(flags).itertuples(index=False):
            a,b=sorted([r.test_source_id,r.training_source_id]); assert a in parent and b in parent
            union(a,b); edges.setdefault((a,b),{'screen_similarity':None,'previous_similarity':None})['previous_similarity']=float(r.char_tfidf_cosine_similarity)
    group={s:'TG_'+root(s) for s in ids}
    o['template_group_id']=o.source_id.map(group)
    mixed=set(o.groupby('template_group_id').label.nunique().loc[lambda x:x>1].index)
    o['review_reason']=o.apply(lambda r:'; '.join((["ambiguous_category:"+r.attack_type] if r.attack_type in AMBIGUOUS and r.label==1 else [])+(['mixed_label_template_group'] if r.template_group_id in mixed else [])) or 'routine_provenance_and_label_review',axis=1)
    o['review_priority']=o.review_reason.map(lambda x:'P0' if x!='routine_provenance_and_label_review' else 'P2')

    o['pilot_disposition']=o.review_priority.map({'P0':'quarantine','P2':'provisional_keep'})
    o['label_status']='unverified'
    o['reviewer_1_label']='';o['reviewer_2_label']='';o['adjudicated_label']='';o['evidence_reference']='';o['review_status']='pending'
    meta=o.set_index('source_id')[['template_group_id','review_reason','review_priority','pilot_disposition','label_status']]
    audit=d.join(meta,on='source_id');audit['original_label']=audit.label
    audit['verified_label']=''
    kept=audit[audit.pilot_disposition.eq('provisional_keep')].copy(); held=audit[audit.pilot_disposition.eq('quarantine')].copy()
    assert len(kept)+len(held)==len(d)
    assert not set(kept.source_id)&set(held.source_id)
    assert audit.label.equals(d.label)
    out.mkdir(parents=True,exist_ok=True)
    audit.to_csv(out/f'{prefix}_review_all.csv',index=False,encoding='utf-8-sig')
    kept.to_csv(out/f'{prefix}_provisional_pilot.csv',index=False,encoding='utf-8-sig')
    held.to_csv(out/f'{prefix}_quarantine.csv',index=False,encoding='utf-8-sig')
    o[['source_id','label','attack_type','URL','template_group_id','review_reason','review_priority','pilot_disposition','label_status','reviewer_1_label','reviewer_2_label','adjudicated_label','evidence_reference','review_status']].rename(columns={'label':'original_label'}).to_csv(out/'source_label_review.csv',index=False,encoding='utf-8-sig')
    pd.DataFrame([dict(source_a=a,source_b=b,template_group_id=group[a],**vals) for (a,b),vals in sorted(edges.items())],columns=['source_a','source_b','template_group_id','screen_similarity','previous_similarity']).to_csv(out/'template_similarity_edges.csv',index=False)
    def stats(x):
        return {'rows':len(x),'sources':x.source_id.nunique(),'label_0':int(x.label.eq(0).sum()),'label_1':int(x.label.eq(1).sum()),'template_groups':x.template_group_id.nunique(),'url_metadata_counts':{str(k):int(v) for k,v in x.groupby(['label','URL']).size().items()}}
    counts=o.groupby('template_group_id').size()
    info={'original_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'label_changes':0,'verified_labels':0,'screen_threshold':THRESHOLD,'screen_scope':'All ORIGINAL records, character 3-5 grams; screening-only normalization; connected components; optional prior flags merged','similarity_edges':len(edges),'multi_source_groups':int(counts.gt(1).sum()),'sources_in_multi_source_groups':int(counts[counts.gt(1)].sum()),'mixed_label_groups':len(mixed),'ambiguous_categories':sorted(AMBIGUOUS),'all':stats(audit),'provisional_pilot':stats(kept),'quarantine':stats(held),'quarantine_categories':{str(k):int(v) for k,v in held.attack_type.value_counts().items()},'notes':'No text changed; all inherited binary labels preserved. No independently verified labels. Provisional pilot only; new grouping must be used in next split; grouping does not certify campaign independence.'}
    (out/'cleaning_summary.json').write_text(json.dumps(info,indent=2),encoding='utf-8')
    print(json.dumps(info,indent=2))

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--data',type=Path,required=True);p.add_argument('--out',type=Path,required=True);p.add_argument('--flags',type=Path);p.add_argument('--prefix',default='Arabic_SMS_8_Patterns',help='Output file prefix');a=p.parse_args();run(a.data,a.out,a.flags,a.prefix)
