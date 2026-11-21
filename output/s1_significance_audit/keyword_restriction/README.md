# S1 keyword-restriction diagnostic

Date: 2026-10-20. Figure 5.1.2, Scope 1 intensity, Tier 1 dummy, window 1, lag 1, log-level panel.

**Restricting V1/V2 to exactly the test run’s parsed chunks does not restore the negative association. Classification differences on identical shared text and prompt context drive most of the coefficient movement.**

## Design and verification

Reconstructed S1 using the original filing-to-fiscal-year mapping, original genre/date eligibility rules, ANY across eligible chunks, and an exact one-year lag. Full reconstructions match every original S1 value on the common complete-case sample. All regressions use the same 4,791 observations and 1,186 companies, identical outcome winsorization, company/year fixed effects, and firm-clustered standard errors. Exact sample hashes agree across every regression. Common-sample endpoints reproduce the previous audit.

The primary decomposition freezes all other Tier 1 flags, financial controls and log_n_chunks at test values. Thus only the S1 evidence changes. “Full V1/V2” below is a diagnostic hybrid with their S1 and test background inputs, not the original full-run regression. Additional comparisons freeze the background at each new run’s values.

## Primary comparison: test background held fixed

| S1 source | Pooled coefficient | SE | p | Separate coefficient | p |
|---|---:|---:|---:|---:|---:|
| test_trucost_full | -0.080418 | 0.037635 | 0.032819 | -0.087584 | 0.015812 |
| trucost_v1_restricted | 0.030475 | 0.039734 | 0.443242 | 0.022371 | 0.566811 |
| trucost_v1_old_requests | 0.030185 | 0.039824 | 0.448627 | 0.022083 | 0.572730 |
| trucost_v1_full | 0.034464 | 0.039939 | 0.388361 | 0.026557 | 0.499320 |
| trucost_v2_restricted | 0.020200 | 0.039454 | 0.608766 | 0.012326 | 0.751043 |
| trucost_v2_old_requests | 0.020452 | 0.039567 | 0.605324 | 0.012585 | 0.746694 |
| trucost_v2_full | 0.028251 | 0.039893 | 0.478973 | 0.020335 | 0.605155 |

Definitions: `restricted` uses only the 177,041 keys in test’s parsed output; `old_requests` uses all 187,358 keys requested in test; `full` uses all available parsed labels in the named run.

## Extra parsed chunks are not all new keyword selections

Of 43,985 V1/V2 parsed keys absent from test’s parsed output, 10,317 were already present in test’s request/reference set. Only 33,668 keys are additional to the original requested set. The reason for the 10,317 missing parsed test outputs is not diagnosed here. Treating all 43,985 as keyword additions would conflate selection and output availability.

| Run | Added keys matching old keyword list | S1 flips: parsed subset → old requests | S1 flips: old requests → full | S1 flips: parsed subset → full | Restricted S1 disagreements with test |
|---|---:|---:|---:|---:|---:|
| trucost_v1 | 0 | 1 | 22 | 23 | 590 |
| trucost_v2 | 0 | 2 | 23 | 25 | 597 |

All flip counts refer to the final 4,791 observations, not the pre-singleton sample. Extra chunks only change S1 when no included chunk was already S1-positive. The two intermediate flip counts add because the evidence sets are nested. The old-keyword check uses the pipeline’s case-insensitive literal-substring matching rule.

## Verify identical content and context

All 177,041 shared parsed chunks have identical SHA-256 text hashes. Archived request JSONL shards were scanned for every parsed key in each run, verifying full messages (system and user) and the response schema, rather than relying on prompt-version metadata.

| Run | Parsed request keys verified | Shared messages different | Shared response schemas different | Settings |
|---|---:|---:|---:|---|
| test_trucost | 177041 | 0 | 0 | `[{"model": "gpt-5.4-nano", "temperature": 0}]` |
| trucost_v1 | 221026 | 0 | 0 | `[{"model": "gpt-6-luna", "reasoning_effort": "none", "temperature": 0}]` |
| trucost_v2 | 221026 | 0 | 0 | `[{"model": "gpt-6-luna", "reasoning_effort": "none", "temperature": 0}]` |

The test run uses gpt-5.4-nano at temperature 0; V1/V2 use gpt-6-luna at temperature 0 with reasoning_effort=none. On shared inputs, classification differences are therefore attributable to the extraction/model configuration and generation behavior rather than different messages or schema. This comparison does not separately identify model versus reasoning-setting versus stochastic effects, or determine which labels are more accurate.

## New-run backgrounds as a cross-check

| Background | S1 source | Pooled coefficient | p |
|---|---|---:|---:|
| trucost_v1 | test_trucost_full | -0.090621 | 0.011753 |
| trucost_v1 | trucost_v1_restricted | 0.018818 | 0.637399 |
| trucost_v1 | trucost_v1_old_requests | 0.018580 | 0.642520 |
| trucost_v1 | trucost_v1_full | 0.023648 | 0.556992 |
| trucost_v2 | test_trucost_full | -0.089691 | 0.012513 |
| trucost_v2 | trucost_v2_restricted | 0.008299 | 0.832074 |
| trucost_v2 | trucost_v2_old_requests | 0.008665 | 0.825406 |
| trucost_v2 | trucost_v2_full | 0.017359 | 0.661427 |

The negative association remains absent after restriction under both background choices and in separate regressions. These are descriptive input-swap diagnostics, not a formal statistical test of differences between dependent estimates, nor evidence of a causal effect of actions on emissions.

## Files and reproduction

- `regressions.csv`: all estimates, uncertainty intervals and sample diagnostics.
- `validation.json`: reconstruction, text and final-sample classification counts.
- `request_context.json`: archived message/schema/settings checks.
- `trucost_v1_firmyear_comparison.csv` and `trucost_v2_firmyear_comparison.csv`: S1 under each evidence restriction; year is outcome year, with S1 lagged one year.

From repository root, run `.venv/bin/python output/s1_significance_audit/keyword_restriction.py`, then `.venv/bin/python output/s1_significance_audit/verify_request_context.py`, then `.venv/bin/python output/s1_significance_audit/write_keyword_report.py`. No production panels, configurations, saved paper regressions or figures are modified.
