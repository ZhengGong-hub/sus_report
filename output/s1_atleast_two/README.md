# At least two Tier-2 S1 action categories

Completed 4 November 2026. No production data/configuration changed; no code committed or pushed.

## Definition

Count the six positive action-category dummies in the lagged company-year: energy efficiency, fuel switching, onsite renewables, F-gas substitution, methane/fugitive controls and process-emission measures. Set the new indicator to 1 if the count is at least two, and 0 otherwise. Broad S1 is ignored. This means two distinct action categories, not two positive chunks; they need not occur together in the same chunk.

The comparison group now contains company-years with zero OR exactly one category. The previous any-one indicator compared one-or-more categories against zero. Thus, changing this threshold changes the contrast rather than simply strengthening the same treatment definition.

## Common-sample results

All results use the same 4,791 observations and 1,186 firms, one-year lag, log Scope 1 emissions intensity, company/year fixed effects and firm-clustered CRV1 inference. Other Tier-1 flags and original run-specific controls are retained in the joint specification. The separate specification uses controls alone. Outcome winsorization is fixed at the previous full-common-sample cutoffs.

| Run | Any one: joint coefficient (p) | At least two: joint coefficient (p) | At least two: separate coefficient (p) |
|---|---:|---:|---:|
| Old run | -0.079247 (0.033375) | +0.063457 (0.013733) | +0.058689 (0.019423) |
| New V1 | +0.008586 (0.836236) | +0.026864 (0.318479) | +0.024526 (0.345213) |
| New V2 | -0.011134 (0.783783) | +0.026935 (0.320470) | +0.024864 (0.354373) |

The any-one regressions were rerun and reproduce the prior union diagnostic exactly. The two-category indicator is positive in all runs: statistically significant at the unadjusted 5% level in the old run and insignificant in both new runs.

## Prevalence and within-company variation

| Run | Zero categories | Exactly one | Two or more | Firms switching across the two-category threshold |
|---|---:|---:|---:|---:|
| Old run | 1015 | 1488 | 2288 | 559 |
| New V1 | 970 | 1522 | 2299 | 562 |
| New V2 | 975 | 1557 | 2259 | 556 |

Approximately 47–48% of observations meet the stricter threshold, compared with 79–80% under any-one. There are more than 550 switching firms in each run, so the nonnegative coefficients are not simply a lack of within-company variation.

## Mild-filter checks

| Size retained | Minimum usable years | Old two-category coefficient (p) | New V1 coefficient (p) | New V2 coefficient (p) |
|---|---:|---:|---:|---:|
| 100% | 2 | +0.0635 (0.0137) | +0.0269 (0.3185) | +0.0269 (0.3205) |
| 100% | 3 | +0.0583 (0.0298) | +0.0266 (0.3360) | +0.0288 (0.3055) |
| 95% | 2 | +0.0681 (0.0097) | +0.0301 (0.2709) | +0.0315 (0.2512) |
| 95% | 3 | +0.0630 (0.0212) | +0.0255 (0.3648) | +0.0292 (0.3077) |
| 90% | 2 | +0.0701 (0.0093) | +0.0352 (0.2075) | +0.0375 (0.1788) |
| 90% | 3 | +0.0656 (0.0186) | +0.0292 (0.3085) | +0.0342 (0.2370) |

Every tested two-category coefficient is positive, including the separate specifications. All six mild samples have at least 833 firms. The size ranking is the same retrospective peak observed Log Market Cap through 2025 used in prior diagnostics; units/currency are not independently verified. Starting years 2010–2013 and minimum-one/minimum-two histories are equivalent under the existing lag/eligibility and singleton rules.

## Interpretation

A stricter action threshold does not recover a negative association. The old-run sign reversal suggests the original negative result is not evidence of a simple monotonic relationship between the number of reported action categories and subsequent emissions intensity. However, threshold comparisons alone do not establish which count group drives the reversal or that more actions cause higher emissions. Firm selection into more action categories, category composition, timing and reporting behavior remain possible explanations.

The outcome is emissions intensity, not absolute emissions. These are exploratory unadjusted p-values after earlier specification searches. Only the requested two-category threshold was added; no search of thresholds three through six was performed.

## Outputs

- regressions.csv: all 72 estimates for any-one/at-least-two, two specifications, three extraction runs and six distinct mild samples.
- counts.csv: prevalence and switchers.
- company_year_indicators.csv: action-category counts and binary indicators for all common-sample company-years.
- methods.json: exact definition and estimation settings.
