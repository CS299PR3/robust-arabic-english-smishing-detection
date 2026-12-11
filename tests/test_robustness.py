import argparse
import hashlib
import re
from pathlib import Path
import pandas as pd
import sklearn
from sklearn.model_selection import train_test_split
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.metrics import accuracy_score, precision_score, recall_score, f1_score, confusion_matrix

p = argparse.ArgumentParser()
p.add_argument('dataset', type=Path)
p.add_argument('--out', type=Path, default=Path('results/robustness'))
a = p.parse_args()
a.out.mkdir(parents=True, exist_ok=True)
df = pd.read_csv(a.dataset)
df.columns = df.columns.str.strip().str.lower()
df['label'] = df['label'].astype('string').str.strip().str.lower().map({'ham':0,'0':0,'0.0':0,'smishing':1,'1':1,'1.0':1})
df = df.dropna(subset=['label','source_id']).copy()
df['label'] = df['label'].astype(int)
df['text'] = df['text'].fillna('').astype(str).str.strip()
df = df[df.text != ''].copy()
df['key'] = df.text.map(lambda x: re.sub(r'\s+', ' ', x.casefold()).strip())
df = df[df.groupby('key').label.transform('nunique') == 1].drop_duplicates('key')
assert df.groupby('source_id').label.nunique().eq(1).all()
groups = df[['source_id','label']].drop_duplicates()
train, hold = train_test_split(groups, test_size=10, random_state=42, stratify=groups.label)
val, test = train_test_split(hold, test_size=6, random_state=42, stratify=hold.label)
assert not (set(train.source_id)&set(test.source_id) or set(train.source_id)&set(val.source_id) or set(val.source_id)&set(test.source_id))
tr = df[df.source_id.isin(train.source_id)]
te = df[df.source_id.isin(test.source_id)].copy()
model = Pipeline([('tfidf',TfidfVectorizer(ngram_range=(1,2),max_features=10000,lowercase=True)),('logreg',LogisticRegression(max_iter=1000,C=1.0,random_state=42,solver='lbfgs',class_weight='balanced'))])
model.fit(tr.text,tr.label)
# Fixed, class-independent formatting perturbations; no search or optimization.
transforms = {
 'Clean': lambda s:s,
 'Arabic variation':lambda s:s.translate(str.maketrans({'ي':'ی','ك':'ک'})),
 'Tatweel':lambda s:re.sub(r'([بتثجحخسشصضطظعغفقكلمنهي])(?=[\u0621-\u064A])',r'\1ـ',s,count=1),
 'Diacritics':lambda s:re.sub(r'([بتثجحخسشصضطظعغفقكلمنهي])(?![\u064b-\u0652])',r'\1َ',s,count=1),
 'Fullwidth Latin':lambda s:re.sub(r'[A-Za-z]+',lambda m:''.join(chr(ord(c)+0xFEE0) for c in m.group()),s,count=1),
 'Uppercase':lambda s:s.upper(),
 'Extra whitespace':lambda s:re.sub(r' +','   ',s),
}
y=te.label.to_numpy()
idx=list(model.classes_).index(1)
clean_scores=model.predict_proba(te.text)[:,idx]
clean_pred=(clean_scores>=0.5).astype(int)
summary=[]; details=[]
for name, transform in transforms.items():
    texts=te.text.map(transform)
    changed=(texts != te.text).to_numpy()
    scores=model.predict_proba(texts)[:,idx]
    pred=(scores>=0.5).astype(int)
    tn,fp,fn,tp=confusion_matrix(y,pred,labels=[0,1]).ravel()
    summary.append(dict(condition=name,n=len(y),changed=int(changed.sum()),changed_phishing=int((changed&(y==1)).sum()),changed_legitimate=int((changed&(y==0)).sum()),accuracy=accuracy_score(y,pred),precision=precision_score(y,pred,zero_division=0),recall=recall_score(y,pred,zero_division=0),f1=f1_score(y,pred,zero_division=0),fpr=fp/(fp+tn),tn=tn,fp=fp,fn=fn,tp=tp,new_fn=int(((y==1)&(clean_pred==1)&(pred==0)).sum()),new_fp=int(((y==0)&(clean_pred==0)&(pred==1)).sum())))
    for j,(_,r) in enumerate(te.iterrows()):
        details.append(dict(condition=name,row_id=int(r.name),source_id=r.source_id,label=int(y[j]),changed=bool(changed[j]),clean_prediction=int(clean_pred[j]),prediction=int(pred[j]),clean_score=float(clean_scores[j]),score=float(scores[j])))
result=pd.DataFrame(summary)
result['recall_drop_pp']=(result.loc[0,'recall']-result.recall)*100
result.to_csv(a.out/'robustness_summary.csv',index=False)
pd.DataFrame(details).to_csv(a.out/'robustness_predictions.csv',index=False)
metadata=f'Dataset SHA-256: {hashlib.sha256(a.dataset.read_bytes()).hexdigest()}\nscikit-learn: {sklearn.__version__}\nTrain: {len(tr)}; validation: {df.source_id.isin(val.source_id).sum()}; test: {len(te)}; test source IDs: {te.source_id.nunique()}\nTest source counts by label: {te.groupby("label").source_id.nunique().to_dict()}\nThreshold: 0.50; seed: 42\n'
(a.out/'run_info.txt').write_text(metadata,encoding='utf-8')
print(metadata)
print(result.to_string(index=False))
