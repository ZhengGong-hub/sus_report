"""Restrict S1 evidence to parsed test chunk keys; no production outputs changed."""
from pathlib import Path
import hashlib,json,re
import numpy as np
import pandas as pd
import yaml
import carbontax.regression.regressor as mod
from carbontax.regression.panel_builder import PanelBuilder
from carbontax.regression.estimator import fe_ols
OUT=Path('output/s1_significance_audit/keyword_restriction'); OUT.mkdir(exist_ok=True)
RUNS=['test_trucost','trucost_v1','trucost_v2']; S='tier1_S1_any'; Y='intensity_ghg_scope_1'
frames={}; xs={}; chunks={}; filings={}; rows=[]; validation={}
old_keywords=yaml.safe_load(Path('config/run_test_trucost.yaml').read_text())['prepare_batch_input']['filter_keywords']
old_pattern='|'.join(re.escape(k) for k in old_keywords)
requested=pd.read_parquet('batch_folder/test_trucost/batch_ref.parquet',columns=['filingId','chunk_ids']).astype({'filingId':'string','chunk_ids':'string'}).set_index(['filingId','chunk_ids']).index
class Captured(Exception): pass
for run in RUNS:
 cfg=yaml.safe_load(Path(f'config/run_{run}.yaml').read_text())
 reg=mod.Regressor(run,cfg['regression']['specs'])
 p=pd.read_csv(f'batch_folder/{run}/regression/panel.csv',dtype={'companyid':'string'},low_memory=False)
 f=pd.read_csv(f'batch_folder/{run}/regression/factor_controls.csv',dtype={'companyid':'string'})
 cols=reg.factor_controls.columns+reg.factor_controls.indicators
 p=p.merge(f[['companyid','year']+cols],on=['companyid','year'],validate='many_to_one')
 def capture(d,y,x,fe,cluster):
  frames[run]=d.copy().set_index(['companyid','year']); xs[run]=x; raise Captured()
 mod.fe_ols=capture
 try: reg._estimate(p,Y,'tier1',1,1,['companyid','year'],'log','pooled')
 except Captured: pass
 builder=PanelBuilder(run,cfg['regression']['panel'],cfg['data'])
 filings[run]=builder._load_filings()
 if builder.strict_report_date_match: filings[run]=filings[run].loc[filings[run].trucost_matched].copy()
 parts=[]
 for part in pd.read_csv(f'batch_folder/{run}/parsed_aggregated_batch_output.csv',usecols=['filingId','chunk_ids','tier1_S1','chunks'],dtype={'filingId':'string','chunk_ids':'string'},chunksize=10000):
  part['old_keyword_match']=part.chunks.str.contains(old_pattern,case=False,na=False)
  part['text_hash']=part.chunks.map(lambda s:hashlib.sha256(s.encode()).hexdigest()); parts.append(part.drop(columns='chunks'))
 chunks[run]=pd.concat(parts,ignore_index=True).set_index(['filingId','chunk_ids']); assert chunks[run].index.is_unique
 print('Loaded',run,flush=True)
mod.fe_ols=fe_ols
common=frames[RUNS[0]].index
for d in frames.values(): common=common.intersection(d.index)
common=common.sort_values(); ds={k:d.loc[common].copy() for k,d in frames.items()}
y=np.log(ds[RUNS[0]][Y]); clipped=y.clip(*y.quantile([.01,.99]).to_numpy())
for d in ds.values(): d['dep_y']=clipped
base=ds[RUNS[0]]; flags=[c for c in xs[RUNS[0]] if c.startswith('tier1_')]; controls=[c for c in xs[RUNS[0]] if c not in flags]
effective=base.copy()
while True:
 keep=(effective.groupby(level=0)[S].transform('size')>1)&(effective.groupby(level=1)[S].transform('size')>1)
 if keep.all(): break
 effective=effective.loc[keep]
assert len(effective)==4791

def aggregate(run,c):
 d=c.reset_index().merge(filings[run][['filingId','companyid','year']],on='filingId',validate='many_to_one')
 a=d.groupby(['companyid','year']).tier1_S1.max().rename(S).reset_index()
 a['year']+=1 # report year to lag-1 outcome year
 return a.set_index(['companyid','year'])[S].reindex(common)

def fit(d,background,label):
 for mode,x in [('pooled',flags+controls),('separate',[S]+controls)]:
  t,g=fe_ols(d.reset_index(),'dep_y',x,['companyid','year'],'companyid')
  a=t.set_index('term').loc[S].to_dict(); rows.append(dict(background=background,S1_source=label,mode=mode,**a,**g))
  assert g['n_obs']==4791

s1={}; testkeys=chunks[RUNS[0]].index
for run in RUNS:
 full=aggregate(run,chunks[run]); assert full.notna().all(); assert np.array_equal(full,ds[run][S])
 shared=testkeys.intersection(chunks[run].index); restricted=aggregate(run,chunks[run].loc[shared]); assert restricted.notna().all()
 assert (restricted<=full).all()
 s1[run+'_full']=full
 if run!=RUNS[0]:
  s1[run+'_restricted']=restricted
  request_subset=aggregate(run,chunks[run].loc[chunks[run].index.intersection(requested)]); assert request_subset.notna().all()
  s1[run+'_old_requests']=request_subset
  a=restricted.loc[effective.index]; b=full.loc[effective.index]; test=base.loc[effective.index,S]
  validation[run]={'shared_keys':len(shared),'shared_text_mismatches':int((chunks[RUNS[0]].loc[shared,'text_hash']!=chunks[run].loc[shared,'text_hash']).sum()),'restricted_to_full_0_to_1':int((a!=b).sum()),'restricted_vs_test_changed':int((a!=test).sum()),'restricted_vs_test_0_to_1':int(((test==0)&(a==1)).sum()),'restricted_vs_test_1_to_0':int(((test==1)&(a==0)).sum()),'restricted_positive_rate':float(a.mean()),'full_positive_rate':float(b.mean()),'test_positive_rate':float(test.mean())}
  validation[run].update({'extra_previously_requested':len(chunks[run].index.difference(testkeys).intersection(requested)), 'extra_new_request_keys':len(chunks[run].index.difference(requested)), 'new_request_keys_matching_old_keywords':int(chunks[run].loc[chunks[run].index.difference(requested),'old_keyword_match'].sum()), 'old_requests_to_full_flips':int((request_subset.loc[effective.index]!=b).sum()), 'parsed_to_old_requests_flips':int((request_subset.loc[effective.index]!=a).sum())})
  comparison=pd.DataFrame({'test':base[S],'restricted':restricted,'old_requests':request_subset,'full':full}); comparison.loc[effective.index].to_csv(OUT/f'{run}_firmyear_comparison.csv')
# Primary decomposition: freeze all other inputs at test values.
for source,s in s1.items():
 d=base.copy(); d[S]=s; fit(d,'test_trucost',source)
# Repeat with each new run's other action flags and report-length control held fixed.
for run in RUNS[1:]:
 for source in [RUNS[0]+'_full',run+'_restricted',run+'_old_requests',run+'_full']:
  d=ds[run].copy(); d[S]=s1[source]; fit(d,run,source)
result=pd.DataFrame(rows)
assert result.sample_hash.nunique()==1
# Verify original common-sample endpoint estimates against the preceding audit.
old=pd.read_csv('output/s1_significance_audit/decomposition.csv')
for run in RUNS:
 for mode in ['pooled','separate']:
  got=result[(result.background==run)&(result.S1_source==run+'_full')&(result['mode']==mode)].iloc[0]
  expected=old[(old.scenario==run+'_common')&(old['mode']==mode)].iloc[0]
  assert np.allclose(got[['coef','se','p']].astype(float),expected[['coef','se','p']].astype(float),rtol=1e-7,atol=2e-8)
result.to_csv(OUT/'regressions.csv',index=False)
(OUT/'validation.json').write_text(json.dumps(validation,indent=2))
print(result[['background','S1_source','mode','coef','se','p','n_obs']].to_string(index=False)); print(json.dumps(validation,indent=2))
