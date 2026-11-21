from pathlib import Path
import json
import numpy as np
import pandas as pd
import yaml
import carbontax.regression.regressor as mod
from carbontax.regression.estimator import fe_ols
OUT=Path('output/s1_significance_audit')
RUNS=['test_trucost','trucost_v1','trucost_v2']; S='tier1_S1_any'; Y='intensity_ghg_scope_1'
frames={}; xs={}; rows=[]
class Captured(Exception): pass
for run in RUNS:
 cfg=yaml.safe_load(Path(f'config/run_{run}.yaml').read_text())['regression']['specs']
 reg=mod.Regressor(run,cfg)
 p=pd.read_csv(f'batch_folder/{run}/regression/panel.csv',dtype={'companyid':'string'},low_memory=False)
 factors=pd.read_csv(f'batch_folder/{run}/regression/factor_controls.csv',dtype={'companyid':'string'})
 cols=reg.factor_controls.columns+reg.factor_controls.indicators
 p=p.merge(factors[['companyid','year']+cols],on=['companyid','year'],validate='many_to_one')
 def capture(d,y,x,fe,cluster):
  frames[run]=d.copy().set_index(['companyid','year']); xs[run]=x; raise Captured()
 mod.fe_ols=capture
 try: reg._estimate(p,Y,'tier1',1,1,['companyid','year'],'log','pooled')
 except Captured: pass
mod.fe_ols=fe_ols
flags=[c for c in xs[RUNS[0]] if c.startswith('tier1_')]; controls=[c for c in xs[RUNS[0]] if c not in flags]
def fit(d,label):
 for mode,x in [('pooled',flags+controls),('separate',[S]+controls)]:
  t,g=fe_ols(d.reset_index(),'dep_y',x,['companyid','year'],'companyid'); a=t.set_index('term').loc[S].to_dict(); rows.append(dict(scenario=label,mode=mode,**a,**g))
for run,d in frames.items(): fit(d,run+'_original')
common=frames[RUNS[0]].index
for d in frames.values(): common=common.intersection(d.index)
common=common.sort_values(); ds={k:d.loc[common].copy() for k,d in frames.items()}
y=np.log(ds[RUNS[0]][Y]); clipped=y.clip(*y.quantile([.01,.99]).to_numpy())
for run,d in ds.items():
 d['dep_y']=clipped; fit(d,run+'_common')
base=ds[RUNS[0]]
stats={}
for run in RUNS[1:]:
 v=ds[run]
 for label,cols in [('S1_only',[S]),('other_flags',[c for c in flags if c!=S]),('all_flags',flags),('chunk_control',['log_n_chunks']),('all_flags_and_chunk',flags+['log_n_chunks'])]:
  d=base.copy(); d[cols]=v[cols]; fit(d,run+'_swap_'+label)
 changed=base[S]!=v[S]
 stats[run]={'common_complete_cases':len(common),'S1_changed':int(changed.sum()),'zero_to_one':int(((base[S]==0)&(v[S]==1)).sum()),'one_to_zero':int(((base[S]==1)&(v[S]==0)).sum()),'firms_affected':int(common[changed].get_level_values(0).nunique()),'test_positive_rate':float(base[S].mean()),'new_positive_rate':float(v[S].mean()),'raw_correlation':float(base[S].corr(v[S])),'within_firm_correlation':float((base[S]-base[S].groupby(level=0).transform('mean')).corr(v[S]-v[S].groupby(level=0).transform('mean'))),'outcome_max_diff':float((base[Y]-v[Y]).abs().max()),'financial_controls_max_diff':float((base[[c for c in controls if c!='log_n_chunks']]-v[[c for c in controls if c!='log_n_chunks']]).abs().max().max())}
 changes=pd.DataFrame({'test_S1':base[S],'new_S1':v[S],'log_outcome':clipped,'test_chunks':base.log_n_chunks,'new_chunks':v.log_n_chunks}); changes[changed].to_csv(OUT/f'{run}_changed_firmyears.csv')
 for name,d in [('test',base),('new',v)]:
  stats[run][name+'_switchers']=int((d[S].groupby(level=0).nunique()>1).sum())
pd.DataFrame(rows).to_csv(OUT/'decomposition.csv',index=False)
(OUT/'stats.json').write_text(json.dumps(stats,indent=2))
print(pd.DataFrame(rows)[['scenario','mode','coef','se','p','n_obs']].to_string(index=False)); print(json.dumps(stats,indent=2))
# Validate reconstructed originals against the saved figure coefficients.
result=pd.DataFrame(rows)
for run in RUNS:
 saved=pd.read_csv(f'batch_folder/{run}/regression/results.csv')
 saved=saved[(saved.y==Y)&(saved.window==1)&(saved.lag==1)&(saved.action_measure=='dummy')&(saved.term==S)&(saved['transform']=='log')]
 for _,r in saved.iterrows():
  got=result[(result.scenario==run+'_original')&(result['mode']==r.regression_mode)].iloc[0]
  assert np.allclose(got[['coef','se','p']].astype(float),r[['coef','se','p']].astype(float),rtol=1e-7,atol=2e-8)
# Iteratively remove singleton company and year fixed-effect groups.
retained=base.copy()
while True:
 keep=(retained.groupby(level=0)[S].transform('size')>1)&(retained.groupby(level=1)[S].transform('size')>1)
 if keep.all(): break
 retained=retained.loc[keep]
effective=retained.index
assert len(effective)==4791
es={}
for run in RUNS[1:]:
 a=base.loc[effective,S]; b=ds[run].loc[effective,S]
 es[run]={'n':len(a),'changed':int((a!=b).sum()),'0_to_1':int(((a==0)&(b==1)).sum()),'1_to_0':int(((a==1)&(b==0)).sum()),'firms_affected':int(a[a!=b].index.get_level_values(0).nunique()),'within_corr':float((a-a.groupby(level=0).transform('mean')).corr(b-b.groupby(level=0).transform('mean')))}
(OUT/'effective_stats.json').write_text(json.dumps(es,indent=2))
print('Reproduced all six original estimates; effective stats:',es)
