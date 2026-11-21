from pathlib import Path
import hashlib,json
import pandas as pd
OUT=Path('output/s1_significance_audit/keyword_restriction'); OUT.mkdir(exist_ok=True)
runs=['test_trucost','trucost_v1','trucost_v2']; ref={}; checks={}
def digest(x): return hashlib.sha256(json.dumps(x,sort_keys=True,ensure_ascii=False).encode()).hexdigest()
for run in runs:
 keys=set(pd.read_csv(f'batch_folder/{run}/parsed_aggregated_batch_output.csv',usecols=['chunk_ids'],dtype='string').chunk_ids)
 paths=sorted(Path(f'batch_folder/{run}/batch_files').glob('*.jsonl'))
 seen=set(); settings=set(); systems=set(); schemas=set(); mismatch={'messages':0,'schema':0,'settings':0}; matched=0
 for path in paths:
  with path.open() as f:
   for line in f:
    r=json.loads(line); key=r['custom_id']
    if key not in keys: continue
    assert key not in seen; seen.add(key)
    body=r['body']; setting={k:v for k,v in body.items() if k not in ['messages','response_format']}
    settings.add(json.dumps(setting,sort_keys=True)); systems.add(digest([m for m in body['messages'] if m['role']!='user'])); schemas.add(digest(body['response_format']))
    hashes=[digest(body['messages']),digest(body['response_format']),digest(setting)]
    if run==runs[0]: ref[key]=hashes
    elif key in ref:
     matched+=1
     for i,k in enumerate(mismatch): mismatch[k]+=int(hashes[i]!=ref[key][i])
 checks[run]={'request_files':len(paths),'parsed_keys':len(keys),'parsed_keys_found_in_requests':len(seen),'shared_test_requests':matched,'shared_mismatches':mismatch,'distinct_system_contexts':len(systems),'distinct_response_schemas':len(schemas),'settings':[json.loads(s) for s in sorted(settings)]}
 assert seen==keys
 print(run,checks[run],flush=True)
(OUT/'request_context.json').write_text(json.dumps(checks,indent=2))
