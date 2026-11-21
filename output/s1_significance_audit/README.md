# Why Figure 5.1.2 loses its negative S1 association

Audit date: 2026-10-20. Uses current saved panels, annual financial controls, parsed outputs and results. Figure section 5.1.2 is Tier 1 / lag 1 / dummy for Scope 1 emissions intensity. No source data, configurations or paper figures were changed.

## Saved estimates

| Run | Pooled coefficient | SE | p | Separate coefficient | p | Observations |
|---|---:|---:|---:|---:|---:|---:|
| test_trucost | -0.080418 | 0.037635 | 0.032819 | -0.087584 | 0.015812 | 4,791 |
| trucost_v1 | 0.020823 | 0.039878 | 0.601654 | 0.020111 | 0.601103 | 4,853 |
| trucost_v2 | 0.014057 | 0.039391 | 0.721267 | 0.014326 | 0.710167 | 4,853 |

These are the log-level panel, with company and year effects and firm-clustered standard errors. The test result is significant at 5%, not 1%. The delta-log panel is insignificant in all three versions. The main change is the coefficient, not a substantial increase in standard errors. Pooled means joint inclusion of Tier 1 categories; separate includes S1 and the controls.

## Controlled decomposition

Restrict all runs to the intersection of complete-case company-years, use identical outcome winsorization cutoffs, retain the original controls and fixed effects, and change one input block at a time. There are 5,130 complete cases and 4,791 observations after iterative singleton fixed-effect removal. Outcomes and financial controls are exactly identical across the aligned data.

| Input used on this common sample | Pooled S1 coefficient | p |
|---|---:|---:|
| All test inputs | -0.080418 | 0.032819 |
| All V1 inputs | 0.023648 | 0.556992 |
| All V2 inputs | 0.017359 | 0.661427 |
| Test inputs, replace only S1 with V1 | 0.034464 | 0.388361 |
| Test inputs, replace only S1 with V2 | 0.028251 | 0.478973 |
| Test inputs, replace other Tier 1 flags with V1 | -0.088808 | 0.014226 |
| Test inputs, replace report-length control with V1 | -0.082464 | 0.027736 |

Thus the S1 classification itself accounts for the lost negative association. The additional sample, other scope flags and changed report-length control do not explain it. Swaps are diagnostic hybrid regressions, not proposed alternative headline specifications; effects of input changes need not add linearly. Separate regressions reach the same conclusion (see decomposition.csv).

## Why small aggregate differences are misleading

Among the 5,130 common complete cases, test→V1 changes 663 S1 dummies: 315 from 0 to 1 and 348 from 1 to 0, across 499 companies. The mean changes only from 78.28% to 77.64%, but 12.92% of company-year classifications change. Test→V2 changes 665 dummies. The within-company correlation between the old and new S1 variables is 0.501 for V1 and 0.510 for V2. These statistics are before singleton removal; effective_stats.json reports classification counts for the final 4,791 observations.

Company fixed effects identify the coefficient from changes within firms, conditional on year effects and controls. Similar overall adoption rates do not imply similar identifying variation. Opposite classification changes cancel in totals while substantially altering the alignment between action mentions and emissions. The code aggregates the dummy with ANY across chunks: a single changed positive chunk can change an entire company-year when it was the only positive evidence. Switching firms remain numerous (454 in test, 462 in V1, 449 in V2), so merely counting switchers also misses changes in their timing and identities.

## Chunk-level evidence

Current parsed CSVs contain 177,041 test chunks and 221,026 V1/V2 chunks. All test `(filingId, chunk_ids)` keys occur in V1/V2; there are 43,985 additional keys. These are parsed-output counts, distinct from the request/reference counts in earlier comparison notes.

On the 177,041 shared keys, test→V1 changes 18,619 S1 classifications (10.52%): 7,703 false→true and 10,916 true→false. V1 also has 2,002 positive S1 classifications on additional keys. Test→V2 changes 18,717 shared S1 classifications. V1→V2 changes 5,409 S1 classifications across 221,026 identical keys, but produces much more similar regression coefficients.

Expanded keyword coverage alone, with every original classification held fixed, cannot turn an ANY dummy from 1 into 0. The observed downgrades and shared-key disagreements show that changed classifications are material, beyond adding more candidate text. This does not separately identify model quality, prompt/context differences or stochastic generation. Shared keys were compared, not full prompt bytes.

## Interpretation and next step

The negative association is sensitive to the extraction version. This audit identifies its computational source; it does not establish which extraction is correct, demonstrate causality, or test whether the two dependent coefficient estimates are statistically different. A significant coefficient in one version and an insignificant one in another is not itself that test. The contribution of individual firms to the coefficient shift has not been ranked.

The useful next validation is an outcome-blind review of changed S1 evidence, sampling both 0→1 and 1→0 cases and checking whether text describes implemented direct-emissions actions versus targets, generic efficiency, or Scope 2 activity. Decide extraction rules on that evidence and apply them consistently, rather than choosing a version for its p-value. Preserve all three versions as an extraction-sensitivity result.

## Reproduction and files

Run `.venv/bin/python output/s1_significance_audit/audit.py` from the repository root. It reconstructs the original models through the existing estimator, checks all six log-level S1 coefficients/SEs/p-values against saved results, and runs common-sample swaps. `chunks.py` compares parsed S1 labels by chunk keys. These scripts write only into this audit directory.

- `decomposition.csv`: all controlled estimates and diagnostics.
- `stats.json`: common complete-case comparisons.
- `effective_stats.json`: final-sample classification comparisons.
- `trucost_v1_changed_firmyears.csv`, `trucost_v2_changed_firmyears.csv`: changed cases; year is the outcome year and S1 refers to the lagged report.
- `chunks.json`: chunk comparisons.
- `run.log`: estimation warnings and validation output.
