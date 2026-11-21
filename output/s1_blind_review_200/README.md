# Blinded review of 200 S1 disagreements

Completed 21 October 2026. Deliverable: `s1_model_comparison_200.csv` (UTF-8 with BOM, one record per full chunk; embedded newlines are CSV-quoted).

The user reduced the requested target from 1,000 to 200 during review. These are S1-0001 through S1-0200 of the previously prepared, hash-ranked disagreement sample: 198 filings and 169 companies. The original population contains 18,619 shared-chunk disagreements. The 200 include 87 nano=false/luna=true and 113 nano=true/luna=false cases, compared with population counts of 7,703 and 10,916 respectively. Selection preceded judgment and was unrelated to emissions intensity, p-values or model preference. This is not an independently rebalanced 200-case stratified sample; original 1,000-case sampling weights are not carried into this export.

## Results

| Source-model label better supported | Number |
|---|---:|
| GPT-6-luna / trucost_v1 | 82 |
| GPT-5.4-nano / test_trucost | 40 |
| Inconclusive | 78 |

Among 122 clear judgments, 67.2% favor luna and 32.8% favor nano. These are descriptive, unweighted AI adjudications of disagreements, not overall model accuracy, an independent human gold standard, or a statistically validated ranking. Repeated filings/companies and rubric sensitivity also limit generalization. No paid API review calls were made.

| Disagreement direction | Luna supported | Nano supported | Inconclusive |
|---|---:|---:|---:|
| Nano=false, luna=true | 41 | 14 | 32 |
| Nano=true, luna=false | 41 | 26 | 46 |

Luna's advantage is present in both directions, rather than being solely a preference for negative labels. Both models nevertheless have clear misses. For example, nano is better supported for Barnes Group's compressed-air and cooling efficiency measures (S1-0131), Avery Dennison's explicitly owned onsite solar (S1-0152), and Diodes' lighting/chiller upgrades (S1-0187). Luna is better supported for LSI's own-factory efficient lighting (S1-0041), Williams' solar projects not yet operating (S1-0143), Fifth Third's forklifts leased out to clients (S1-0190), and World Kinect's implemented solar hot-water equipment (S1-0195). Read the full per-row reasons for the actual decision, not just these summaries.

## Review method and interpretation

Each entire selected chunk was read directly with source labels, model identities attached to rows, and regression outcomes excluded from the review input. A judgment, exact evidence quotation and chunk-specific explanation were recorded before labels were merged. Identical source text was checked during sample preparation; all 200 quotes were checked as exact substrings, text hashes were validated, and the final CSV was read back to check 200 distinct records and preserved full text.

The archived extraction prompt is the standard. It expressly assigns operational energy efficiency and firm-owned onsite generation to S1, even where ordinary GHG accounting would attribute electricity effects to Scope 2. It requires a concrete reporting-year action and says not to infer beyond the text. Outcomes alone, targets, prospective installations, purchased power, customer/supplier interventions and unrelated air-pollution measures are insufficient.

The main ambiguous boundaries are generic assertions of implemented efficiency programs without a described mechanism, onsite solar without established ownership, and unclear reporting-year implementation. The prompt permits scope-level actions without a named Tier-2 measure, so the threshold for how much detail constitutes a concrete action is genuinely judgment-sensitive. Such cases are excluded from winner counts rather than treating a strict reading as definitive ground truth. A blinded consistency pass revised ten cases; prior judgments and revision reasons are preserved in `blinded_consistency_revisions.jsonl`. The final blinded records and their SHA-256 hash are preserved before source-label comparison.

`adjudicated_S1` is true/false for clear cases and uncertain otherwise. `prompt_conservative_S1` applies the original if-unsure-false fallback; it is not treated as a conclusive model win. `reviewer_leaning_S1` preserves the raw leaning, including earlier positive leanings on ambiguous cases. `better_supported_model` remains inconclusive for every ambiguous case. `comparison_explanation` names the model only after freezing the review and retains the specific reasoning. Full chunk text, source identifiers, both labels, evidence, confidence and provenance are included.

This review does not establish which labels yield a desired regression coefficient, nor justify selecting a classifier because its S1 coefficient is negative or significant. These shared-text cases demonstrate real classification differences independent of additional keyword-selected chunks. Explaining the regression change quantitatively requires mapping classification changes through the company-year aggregation and regression influence; a chunk-level preference count alone does not measure that effect. The prior common-sample keyword-restriction diagnostic is separate, in `../s1_significance_audit/keyword_restriction/`.

Rebuild the export from the frozen direct-review source using `.venv/bin/python output/s1_blind_review_200/assemble.py` from the project root. The original 1,000-case selection remains available in the sibling directory; only these 200 are delivered as reviewed.
