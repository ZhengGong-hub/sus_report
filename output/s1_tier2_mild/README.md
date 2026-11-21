# Tier-2 actions against Scope 1 emissions intensity

Completed 4 November 2026. No production data or configuration changed; no code committed or pushed.

## Main conclusion

There are negative, individually significant Tier-2 associations, but none is from the six S1 action categories in the requested mild-filter grid. The clearest results involve general renewable-electricity purchasing (S2) and upstream transport (S3U). They should not be described as evidence that direct S1 interventions reduce Scope 1 emissions. All reported p-values below are unadjusted exploratory values.

## Experiment

Outcome: log Scope 1 emissions intensity, not absolute Scope 1 emissions. One-year-lagged action dummies, company/year fixed effects, firm-clustered CRV1 inference and original financial/report controls. Three specifications: (1) all supported Tier-2 actions jointly; (2) the six S1 action categories jointly; (3) each supported action separately plus controls. Tier-1 dummies are not included alongside Tier-2 dummies.

Filters: retain 100%, 95% or 90% by peak observed Log Market Cap; minimum 1, 2 or 3 usable years; starting outcome year 2010, 2011, 2012 or 2013; end 2025. The 36 requested combinations reduce to six distinct samples because usable observations begin in 2013 and singleton removal makes minimum one/two equivalent. Unique fits were computed once and mapped to all 36 combinations. There are 480 unique regression fits across the three runs and specification types, producing 996 action-coefficient results.

Every fit has at least 833 firms (the user floor is 500). Sample hashes match across runs and with the previous Tier-1 mild-grid samples. The full original Tier-2 joint regressions were first reproduced against saved estimates. Common-sample comparisons hold outcome winsorization cutoffs fixed; original run-specific controls are retained.

Following the production rule, an action needs at least 30 firms with within-company variation. Unsupported actions are documented in action_support.csv rather than assigned zero effects. All six S1 action categories are supported in every sample; the minimum S1 switcher count is 51. Joint regressor sets can differ across runs/samples because support differs, so these are pipeline-consistent comparisons rather than an identical-RHS action swap.

## Negative significant findings across distinct samples

| Run | Specification | Action | Taxonomy scope | Samples with negative p < .05 | Minimum p |
|---|---|---|---|---:|---:|
| Old run | separate | Business travel | S3U | 2/6 | 0.0460 |
| New V1 | all_tier2_joint | Upstream transport | S3U | 6/6 | 0.0165 |
| New V1 | all_tier2_joint | General renewable-electricity purchasing | S2 | 3/6 | 0.0289 |
| New V1 | separate | Upstream transport | S3U | 1/6 | 0.0450 |
| New V2 | all_tier2_joint | General renewable-electricity purchasing | S2 | 4/6 | 0.0347 |

Upstream transport in new V1 is negative and significant in all six joint-model samples, but significant in only one of six separate-action samples. Renewable-electricity purchasing is significant in three joint-model samples for new V1 and four for new V2; none of its separate-action regressions is significant at 5%. Thus, the findings depend on which other action indicators are controlled for.

## Six S1 categories: unfiltered common-sample joint results

Here only the six S1 categories are entered jointly (plus controls); this is distinct from the all-Tier-2 joint specification. All rows use 4,791 observations and 1,186 firms. Entries are coefficient (p-value).

| Action | Old run | New V1 | New V2 |
|---|---:|---:|---:|
| Energy efficiency | -0.0473 (0.1311) | -0.0081 (0.8272) | -0.0140 (0.6942) |
| Fuel switching | +0.0318 (0.1887) | +0.0175 (0.4959) | +0.0091 (0.7273) |
| Onsite renewables | +0.0491 (0.0436) | +0.0481 (0.0564) | +0.0370 (0.1502) |
| F-gas substitution | +0.0150 (0.7942) | +0.0372 (0.4491) | +0.0382 (0.5051) |
| Methane/fugitive controls | +0.0070 (0.8957) | +0.0664 (0.1694) | +0.0550 (0.2011) |
| Process emissions | -0.0449 (0.1689) | +0.0244 (0.5250) | +0.0196 (0.5861) |

Across all six samples and all three specifications, no S1-category coefficient is negative and significant at 5% in any extraction run. The closest old-run result is energy efficiency, p=0.0863. The smallest p-value for a negative S1-category coefficient in either new run is 0.3907.

## Illustrative new-run estimates

| Run | Size retained | Minimum years | Specification | Action | Coefficient | p |
|---|---:|---:|---|---|---:|---:|
| New V1 | 100% | 2 | All Tier-2 jointly | Upstream transport | -0.0581 | 0.0380 |
| New V1 | 90% | 3 | All Tier-2 jointly | Upstream transport | -0.0697 | 0.0165 |
| New V1 | 90% | 2 | All Tier-2 jointly | General renewable-electricity purchasing | -0.0661 | 0.0289 |
| New V2 | 90% | 3 | All Tier-2 jointly | General renewable-electricity purchasing | -0.0646 | 0.0347 |

## Interpretation and limits

The negative findings concern different scope categories from the outcome. They may reflect co-adoption, broader firm changes, residual confounding or classification boundaries; these regressions do not identify which explanation applies. A favorable sign for an S2/S3 action is not a substitute for validating an S1 mechanism.

The old aggregate S1 coefficient can be significant while individual S1 subcategories are not: the aggregate contains different variation, may include scope-level actions without a specific Tier-2 label, and has different precision. Splitting categories changes the model; this is not itself an inconsistency in estimation.

No coefficient survives Holm correction across all unique action tests and specification types within its extraction run at 5%. The output retains raw p-values and adjusted values, and counts only distinct samples for multiplicity rather than duplicate start-year/history labels. These are exploratory results after several preceding specification searches, not independent validation.

The supplied Log Market Cap peak through 2025 is a retrospective ranking, not a USD threshold; currency/unit comparability has not been independently verified. No new extraction or taxonomy revision was performed.

## Outputs

- distinct_results.csv: all action coefficients, confidence intervals, p-values, adjusted p-values, firms, observations and switchers for six distinct samples.
- all_36_combinations.csv: the same supported-action results mapped to all requested combinations, with duplicate samples explicit through hashes.
- action_summary.csv: sign/significance frequency per action and specification.
- action_support.csv: all 30 action categories, including those excluded for fewer than 30 switching firms.
- methods.json: exact settings and sample hashes.
