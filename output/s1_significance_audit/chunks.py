import pandas as pd,json
from pathlib import Path
runs=['test_trucost','trucost_v1','trucost_v2']; ds={}
for r in runs:
 d=pd.read_csv(f'batch_folder/{r}/parsed_aggregated_batch_output.csv',usecols=['filingId','chunk_ids','tier1_S1']); ds[r]=d.set_index(['filingId','chunk_ids']); assert ds[r].index.is_unique
out={}
for a,b in [('test_trucost','trucost_v1'),('test_trucost','trucost_v2'),('trucost_v1','trucost_v2')]:
 x,z=ds[a],ds[b]; common=x.index.intersection(z.index); xx=x.loc[common,'tier1_S1']; zz=z.loc[common,'tier1_S1']; extra=z.loc[z.index.difference(x.index),'tier1_S1']
 out[a+'__'+b]={'shared_chunk_keys':len(common),'old_only':len(x)-len(common),'new_only':len(z)-len(common),'shared_S1_changed':int((xx!=zz).sum()),'shared_0_to_1':int(((xx==0)&(zz==1)).sum()),'shared_1_to_0':int(((xx==1)&(zz==0)).sum()),'new_only_S1_positive':int(extra.sum())}
Path('output/s1_significance_audit/chunks.json').write_text(json.dumps(out,indent=2)); print(json.dumps(out,indent=2))
