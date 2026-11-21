# Pilot review: ten company-years whose broad S1 classification flips

Completed 4 November 2026. Old run (GPT-5.4-nano) versus new V1 (GPT-6-luna). No paid API calls, source-label edits, regression reruns, commits or pushes.

## Design

Selected five old-negative/new-positive and five old-positive/new-negative cases by fixed SHA-256 rank from the 593 final-sample company-year flips. Both directions were mixed by hash before review. Selection used neither text content, emissions outcomes nor firm influence. This is a balanced pilot, not a proportionally weighted population estimate. The fixed seed and selection logic are documented in manifest.json.

All 20 candidate-positive chunks (positive under either model) were read in full. They cover all positive evidence from either run for the selected cases. All are present in both runs and identical in text; all ten flips also persist when new-run evidence is restricted to old-run chunks. Keywords are therefore not the source of these ten flips.

There are 100 eligible distinct chunks across these company-years; the other 80, negative under both models, were not substantively reviewed. A rejected positive claim therefore means the reviewed candidate evidence does not support S1; it does not prove that the company-year contains no qualifying action elsewhere. Narrative report content was read intact, including any reported performance figures, but regression outcome values were not used or disclosed to the adjudication.

The reviewer saw only case/evidence IDs and full text, without source labels or firm-year regression metadata. Twenty chunk judgments and ten aggregated case judgments were frozen and hashed before unblinding; every evidence quote was checked as an exact source substring. One clear qualifying chunk makes the reviewed case positive. If no clear positive exists but a material ambiguity remains, the case is inconclusive. The original if-unsure-false fallback is preserved separately and is not counted as a decisive model win.

## Result

**New V1 better supported: 4 cases. Old run better supported: 1 case. Inconclusive: 5 cases.** Of the four new-model wins, three correct old false negatives and one rejects an old unsupported positive. The old-model win identifies one new-model false negative. These are Codex AI judgments, not human ground truth.

| Case | Company | Report fiscal year | Old S1 | New V1 S1 | Judgment | Better supported |
|---|---|---:|---|---|---|---|
| FY-01 | Calavo Growers, Inc. | 2020 | False | True | True | New V1 |
| FY-02 | VSE Corporation | 2021 | False | True | uncertain | inconclusive |
| FY-03 | Chipotle Mexican Grill, Inc. | 2020 | False | True | True | New V1 |
| FY-04 | Metallus Inc. | 2022 | True | False | True | Old run |
| FY-05 | Super Micro Computer, Inc. | 2022 | True | False | uncertain | inconclusive |
| FY-06 | SPX Technologies, Inc. | 2022 | True | False | uncertain | inconclusive |
| FY-07 | Pilgrim's Pride Corporation | 2021 | True | False | False | New V1 |
| FY-08 | VAALCO Energy, Inc. | 2019 | False | True | True | New V1 |
| FY-09 | S&P Global Inc. | 2019 | False | True | uncertain | inconclusive |
| FY-10 | TransMedics Group, Inc. | 2022 | True | False | uncertain | inconclusive |

Report fiscal year is the source fiscal-year assignment, not necessarily the publication date. Outcome year is one year later and is separately recorded in the CSV. Company labels come from the source dataset; the Metallus case text refers to TimkenSteel.

## Case explanations

- **FY-01 — Calavo Growers, Inc.:** Implemented LED conversions at two own facilities and 18 installed motion sensors clearly satisfy the original operational-efficiency rule.
- **FY-02 — VSE Corporation:** The specific intervention is an assessment for potential upgrades; certification and lower energy intensity do not identify the implemented measure.
- **FY-03 — Chipotle Mexican Grill, Inc.:** Several chunks establish installed restaurant EMS, including actual HVAC controls, 171 additions in 2020 and quantified savings. Multiple qualifying chunks support a positive company-year.
- **FY-04 — Metallus Inc.:** Actual consolidation of melt/cast operations from Harrison to Faircrest is reported under energy-consumption reduction, with continuing operating benefits. Positive with moderate confidence because the decision is dated 2021 in the 2022 disclosure.
- **FY-05 — Super Micro Computer, Inc.:** The Taiwan campus uses solar, but ownership/control of the panels is unresolved; most detailed efficiencies concern customer products.
- **FY-06 — SPX Technologies, Inc.:** Energy audits, Gemba Walks and Kaizen Reviews identify opportunities, without a specific implemented energy-saving change. The ongoing-program language leaves the action threshold borderline.
- **FY-07 — Pilgrim's Pride Corporation:** Own-facility projects are approved, not demonstrated to be implemented. Commitments, financing and aggregate outcomes do not establish a qualifying action in the reviewed evidence.
- **FY-08 — VAALCO Energy, Inc.:** Employees adopted switching off computers, air conditioners and other equipment when not in use: a concrete current operating practice under the original broad efficiency rule.
- **FY-09 — S&P Global Inc.:** The company reports ongoing efficiency and certified offices without identifying a specific implemented energy-saving intervention.
- **FY-10 — TransMedics Group, Inc.:** Improved device energy efficiency primarily concerns product use, but the text also mentions operation/reuse by the company NOP team. Own-operation versus customer-use boundary is unresolved.

## What this tells us

This small pilot does not support a blanket claim that the new model simply loses economically relevant positives. It recovers clearly implemented actions at Calavo, Chipotle and VAALCO, and removes an unsupported project-approval positive at Pilgrim's. However, it also misses the TimkenSteel/Metallus consolidation evidence, and half the cases have unresolved action/ownership/timing boundaries.

Several clear positives concern energy efficiency, which the original prompt explicitly assigns to S1 even where conventional GHG accounting might attribute electricity savings to Scope 2. The review validates adherence to that original taxonomy, not whether the taxonomy is ideal for explaining Scope 1 emissions intensity.

No conclusion about overall classifier accuracy or the cause of the coefficient shift can be drawn from ten selected cases. These cases change the company-year regression input, but were not selected or ranked by regression influence. A wider outcome-blind review, or an influence analysis after freezing judgments, would be needed to link error corrections to the estimate quantitatively. No regression was rerun using these judgments.

## Files

- company_year_review_10.csv: all ten results, old/new labels, years, judgments, evidence IDs and case-specific reasons.
- chunk_reviews_20.csv: every reviewed chunk with full text, exact quote, judgment, confidence, reasoning and unblinded labels.
- frozen_blinded_chunk_reviews.jsonl / frozen_blinded_case_reviews.jsonl: pre-unblinding judgments.
- frozen_review_hashes.json: hashes of frozen review files.
- manifest.json and evidence_counts.csv: selection protocol and evidence volumes.
