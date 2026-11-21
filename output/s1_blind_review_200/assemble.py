from pathlib import Path
import csv,json,hashlib,collections
src=Path('output/s1_blind_review_1000'); out=Path('output/s1_blind_review_200')
reviews=[json.loads(x) for x in (src/'manual_quality_review.jsonl').read_text().splitlines()]
assert len(reviews)==200 and len({r['example_id'] for r in reviews})==200
review_bytes=(src/'manual_quality_review.jsonl').read_bytes()
(out/'frozen_blinded_reviews.jsonl').write_bytes(review_bytes)
source={r['example_id']:r for r in csv.DictReader((src/'selected_examples_with_labels.csv').open(encoding='utf-8-sig'))}
def boolean(x):
 assert x.lower() in ['true','false']
 return x.lower()=='true'
rows=[]
for r in reviews:
 s=source[r['example_id']]; a=boolean(s['gpt_5_4_nano_S1']);b=boolean(s['gpt_6_luna_S1'])
 assert a!=b and r['evidence_quote'] in s['chunk_text']
 assert hashlib.sha256(s['chunk_text'].encode()).hexdigest()==s['text_sha256']
 clear=r['assessment']=='clear'
 preferred=('gpt-5.4-nano' if a==r['recommended_S1'] else 'gpt-6-luna') if clear else 'inconclusive'
 rows.append({**{k:s[k] for k in ['example_id','filingId','chunk_ids','companyid','companyname','filingDate']},
 'test_trucost_gpt_5_4_nano_S1':a,'trucost_v1_gpt_6_luna_S1':b,
 'adjudicated_S1':str(r['recommended_S1']).lower() if clear else 'uncertain',
 'prompt_conservative_S1':r['recommended_S1'] if clear else False,
 'reviewer_leaning_S1':r['recommended_S1'],'assessment':r['assessment'],'confidence':r['confidence'],
 'better_supported_model':preferred,'evidence_quote':r['evidence_quote'],
 'reason':r['reason'],'comparison_explanation':('Neither model is a conclusive winner because the chunk leaves a material ambiguity. ' if not clear else f'{preferred} supplies the better-supported {str(r["recommended_S1"]).lower()} label. ')+r['reason'],
 'review_method':'Codex direct full-chunk review; source labels hidden until judgments frozen; not human ground truth',
 'identical_chunk_text_across_runs':True,'text_sha256':s['text_sha256'],'selection_hash':s['selection_hash'],'chunk_text':s['chunk_text']})
with (out/'s1_model_comparison_200.csv').open('w',newline='',encoding='utf-8-sig') as f:
 w=csv.DictWriter(f,fieldnames=rows[0]);w.writeheader();w.writerows(rows)
counts=collections.Counter(r['better_supported_model'] for r in rows)
directions=[]
for a in [False,True]:
 sub=[r for r in rows if r['test_trucost_gpt_5_4_nano_S1']==a]
 directions.append({'nano_S1':a,'luna_S1':not a,'n':len(sub),'results':dict(collections.Counter(r['better_supported_model'] for r in sub))})
summary={'n_reviewed':len(rows),'n_clear':sum(r['assessment']=='clear' for r in rows),'n_ambiguous':sum(r['assessment']=='ambiguous' for r in rows),'results':dict(counts),'directions':directions,'unique_filings':len({r['filingId'] for r in rows}),'unique_companies':len({r['companyid'] for r in rows}),'frozen_blinded_reviews_sha256':hashlib.sha256(review_bytes).hexdigest(),'sampling':'First 200 in pre-existing SHA-256-ranked 1000-chunk disagreement sample; target reduced by user during review; no examples selected by verdict or regression outcome.','interpretation':'Conditional on shared-text S1 disagreements; descriptive AI adjudication, not overall model accuracy or human gold labels. Ambiguities are excluded from clear winner counts.','paid_api_calls':0}
(out/'summary.json').write_text(json.dumps(summary,indent=2))
for name in ['original_extraction_prompt.txt','review_rubric.txt','blinded_consistency_revisions.jsonl']:(out/name).write_bytes((src/name).read_bytes())
with (out/'s1_model_comparison_200.csv').open(encoding='utf-8-sig',newline='') as f:
 loaded=list(csv.DictReader(f))
assert len(loaded)==200 and all(a['chunk_text']==b['chunk_text'] for a,b in zip(rows,loaded))
print(json.dumps(summary,indent=2))
