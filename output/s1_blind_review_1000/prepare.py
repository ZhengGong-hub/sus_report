from pathlib import Path
import hashlib,json
import pandas as pd
OUT=Path('output/s1_blind_review_1000'); SEED='s1-independent-review-2026-10-20-v1'
cols=['filingId','chunk_ids','tier1_S1']
a=pd.read_csv('batch_folder/test_trucost/parsed_aggregated_batch_output.csv',usecols=cols,dtype={'filingId':'string','chunk_ids':'string'})
b=pd.read_csv('batch_folder/trucost_v1/parsed_aggregated_batch_output.csv',usecols=cols,dtype={'filingId':'string','chunk_ids':'string'})
m=a.merge(b,on=['filingId','chunk_ids'],suffixes=('_test','_v1'),validate='one_to_one')
m=m[m.tier1_S1_test!=m.tier1_S1_v1].copy(); assert len(m)==18619
m['selection_hash']=[hashlib.sha256(f'{SEED}|{f}|{c}'.encode()).hexdigest() for f,c in zip(m.filingId,m.chunk_ids)]
# Proportional stratification; allocate the largest remainder to reach exactly 1000.
sizes=m.groupby('tier1_S1_test').size(); quotas=(sizes/len(m)*1000).astype(int)
for k in (sizes/len(m)*1000-quotas).sort_values(ascending=False).index[:1000-quotas.sum()]: quotas[k]+=1
sample=pd.concat([m[m.tier1_S1_test==k].sort_values('selection_hash').head(n) for k,n in quotas.items()]).sort_values('selection_hash').reset_index(drop=True)
sample['example_id']=[f'S1-{i:04d}' for i in range(1,1001)]
sample['stratum_population']=sample.tier1_S1_test.map(sizes); sample['stratum_sample']=sample.tier1_S1_test.map(quotas); sample['sampling_weight']=sample.stratum_population/sample.stratum_sample
wanted=set(sample.chunk_ids); texts=[]
for part in pd.read_csv('batch_folder/test_trucost/parsed_aggregated_batch_output.csv',usecols=['filingId','chunk_ids','chunks','companyid','companyname','filingDate'],dtype={'filingId':'string','chunk_ids':'string','companyid':'string'},chunksize=10000):
 texts.append(part[part.chunk_ids.isin(wanted)])
sample=sample.merge(pd.concat(texts),on=['filingId','chunk_ids'],validate='one_to_one')
assert len(sample)==1000 and sample.chunks.notna().all()
sample=sample.rename(columns={'tier1_S1_test':'gpt_5_4_nano_S1','tier1_S1_v1':'gpt_6_luna_S1','chunks':'chunk_text'})
sample['text_sha256']=sample.chunk_text.map(lambda s:hashlib.sha256(s.encode()).hexdigest())
# Recheck identical text in the selected V1 records.
for part in pd.read_csv('batch_folder/trucost_v1/parsed_aggregated_batch_output.csv',usecols=['chunk_ids','chunks'],dtype={'chunk_ids':'string'},chunksize=10000):
 for _,row in part[part.chunk_ids.isin(wanted)].iterrows():
  assert hashlib.sha256(row.chunks.encode()).hexdigest()==sample.set_index('chunk_ids').loc[row.chunk_ids,'text_sha256']
sample.to_csv(OUT/'selected_examples_with_labels.csv',index=False,encoding='utf-8-sig')
with (OUT/'blinded_examples.jsonl').open('w') as f:
 for _,r in sample.iterrows(): f.write(json.dumps({'example_id':r.example_id,'chunk_text':r.chunk_text},ensure_ascii=False)+'\n')
request=sorted(Path('batch_folder/test_trucost/batch_files').glob('*.jsonl'))[0]
with request.open() as f: archived=json.loads(next(f))
prompt=archived['body']['messages'][0]['content']; (OUT/'original_extraction_prompt.txt').write_text(prompt)
metadata={'seed':SEED,'population_disagreements':len(m),'sample_size':len(sample),'sampling':'SHA-256 random ranking within disagreement directions; proportional quotas; fixed before review','strata':[{'test_label':bool(k),'v1_label':not bool(k),'population':int(sizes[k]),'sample':int(quotas[k])} for k in sizes.index],'unique_filings':int(sample.filingId.nunique()),'unique_companies':int(sample.companyid.nunique()),'characters':int(sample.chunk_text.str.len().sum()),'all_selected_texts_identical_across_runs':True,'original_prompt_sha256':hashlib.sha256(prompt.encode()).hexdigest(),'labels_hidden_from_reviewer':True}
(OUT/'sampling_manifest.json').write_text(json.dumps(metadata,indent=2)); print(json.dumps(metadata,indent=2))
