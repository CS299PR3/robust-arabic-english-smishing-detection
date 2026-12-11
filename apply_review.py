"""Apply explicit human-approved source labels to a separate verified-only export.
Approval records are supplied by reviewers; this script cannot verify the evidence itself.
"""
import argparse, json
from pathlib import Path
import pandas as pd

def apply(audit_path,review_path,out):
    data=pd.read_csv(audit_path); reviews=pd.read_csv(review_path,dtype=str,keep_default_na=False)
    required={'source_id','reviewer_1_label','reviewer_2_label','adjudicated_label','evidence_reference','review_status'}
    assert required.issubset(reviews.columns)
    assert not reviews.source_id.duplicated().any(), 'Duplicate source in review file'
    assert set(reviews.source_id)==set(data.source_id), 'Review IDs must match the audit dataset'
    approved=reviews[reviews.review_status.str.strip().str.lower().eq('approved')].copy()
    for col in ['reviewer_1_label','reviewer_2_label','adjudicated_label']:
        assert approved[col].isin(['0','1']).all(), f'Approved records require binary {col}'
    assert approved.evidence_reference.str.strip().ne('').all(), 'Approved records require an evidence reference'
    agreed=approved.reviewer_1_label.eq(approved.reviewer_2_label)
    assert approved.loc[agreed,'adjudicated_label'].eq(approved.loc[agreed,'reviewer_1_label']).all(), 'Adjudication contradicts reviewer agreement'
    final=approved.set_index('source_id').adjudicated_label.astype(int)
    result=data[data.source_id.isin(final.index)].copy(); result['label']=result.source_id.map(final).astype(int)
    result['verified_label']=result.label;result['label_status']='reviewer_approved'
    result['pilot_disposition']='approved';result['review_reason']='see approved review evidence'
    changed=int(result.label.ne(result.original_label).sum())
    out.mkdir(parents=True,exist_ok=True)
    result.to_csv(out/'Arabic_SMS_8_Patterns_reviewed.csv',index=False,encoding='utf-8-sig')
    info={'approved_sources':len(approved),'approved_rows':len(result),'changed_rows':changed,'pending_sources':len(reviews)-len(approved),'note':'Human approval recorded; underlying evidence must be checked by reviewers. Recheck template groups and freeze new split before training.'}
    (out/'review_application_summary.json').write_text(json.dumps(info,indent=2),encoding='utf-8'); print(info)

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--audit',type=Path,required=True);p.add_argument('--review',type=Path,required=True);p.add_argument('--out',type=Path,required=True);a=p.parse_args();apply(a.audit,a.review,a.out)
