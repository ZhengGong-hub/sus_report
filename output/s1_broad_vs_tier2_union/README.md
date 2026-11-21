# Broad S1 versus ANY of six Tier-2 S1 actions

Completed 4 November 2026. No production panels/configurations modified; no code committed or pushed.

## Main result

The old-run negative association survives replacing the directly extracted broad S1 dummy with the union of the six Tier-2 S1 action dummies. Thus, the hypothesis that the old result depends on additional broad-only S1 classifications is not supported by this diagnostic. The new runs remain insignificant after the same reconstruction.

| Run | Broad S1 coefficient (p) | Six-action union coefficient (p) |
|---|---:|---:|
| Old run | -0.080418 (0.032819) | -0.079247 (0.033375) |
| New V1 | +0.023648 (0.556992) | +0.008586 (0.836236) |
| New V2 | +0.017359 (0.661427) | -0.011134 (0.783783) |

All estimates above use the same 4,791 company-years and 1,186 firms. Other Tier-1 categories and original run-specific controls are retained; only the S1 variable is replaced. Company/year fixed effects, firm-clustered CRV1 standard errors, outcome and winsorization are unchanged. The broad-S1 baseline reproduces the previous common-sample audit.

## Construction and validation

Union equals 1 if any of energy_efficiency, fuel_switching, onsite_renewables, fgas_substitution, methane_fugitive or process_emissions equals 1. It is computed from the existing extracted labels, not from a new text review. Tier-1 and Tier-2 inputs were separately passed through the existing regression pipeline so both use the same exact one-year lag, filing eligibility and fiscal-year mapping; unlagged Tier-2 columns in a Tier-1 capture were not used. The six lagged values are all observed binary values. OR across eligible chunks/year and then across six actions is equivalent to asking whether any eligible chunk has any of the six labels.

Outcome is log Scope 1 emissions intensity, not absolute emissions. The common complete-case outcome winsorization cutoffs are fixed. We also repeat broad/union comparisons with controls alone and a three-category model relative to neither-positive observations. The group regressions estimate conditional associations, not an additive decomposition or formal equality test between the broad/union coefficients.

## Where the two definitions disagree

| Run | Both positive | Broad only | Tier-2 union only | Neither |
|---|---:|---:|---:|---:|
| Old run | 3624 | 210 | 152 | 805 |
| New V1 | 3753 | 44 | 68 | 926 |
| New V2 | 3758 | 40 | 58 | 935 |

Old-run broad and reconstructed S1 disagree in 362 company-years (210 + 152), despite similar prevalence. Corresponding discrepancies are 112 in V1 and 98 in V2. These are label-definition disagreements, not automatically evidence that one label is correct. Broad-only observations can contain scope-level actions permitted by the prompt. Union-only observations have an action-specific positive without a broad S1 positive and warrant consistency checking.

## Old-run mutually exclusive groups

All three indicators enter one model with other Tier-1 categories and controls; reference is neither-positive.

| Group | Coefficient | p | Positive company-years |
|---|---:|---:|---:|
| Both broad and union positive | -0.108701 | 0.014360 | 3624 |
| Broad positive, union negative | -0.111411 | 0.046455 | 210 |
| Union positive, broad negative | -0.131240 | 0.041529 | 152 |

The negative association is present in the both-positive group as well as the disagreement groups. The old-run result is therefore not confined to broad-only labels. These exploratory group coefficients do not prove causal reductions or that group effects differ statistically.

With controls alone, the old broad coefficient is -0.087584 (p=0.015812), and the union is -0.086882 (p=0.014232), confirming the main finding without other Tier-1 flags.

## Mild-filter checks

| Size retained | Min usable years | Old union coefficient (p) | New V1 union coefficient (p) | New V2 union coefficient (p) |
|---|---:|---:|---:|---:|
| 100% | 2 | -0.0792 (0.0334) | +0.0086 (0.8362) | -0.0111 (0.7838) |
| 100% | 3 | -0.0753 (0.0586) | +0.0110 (0.8043) | -0.0067 (0.8789) |
| 95% | 2 | -0.0809 (0.0377) | +0.0113 (0.7902) | -0.0117 (0.7820) |
| 95% | 3 | -0.0769 (0.0643) | +0.0161 (0.7252) | -0.0063 (0.8891) |
| 90% | 2 | -0.0817 (0.0423) | -0.0038 (0.9305) | -0.0215 (0.6168) |
| 90% | 3 | -0.0747 (0.0792) | +0.0012 (0.9794) | -0.0163 (0.7231) |

All filtered samples exceed 500 firms. The old union is negative in all six; it is significant at 5% in the three minimum-two-year samples, while requiring three years gives p=0.059–0.079. Neither new union is significant. Minimum one/two and start years 2010–2013 are equivalent as verified in the preceding mild-grid analysis. The size filter remains a retrospective peak-log-market-cap factor ranking, not a verified USD threshold.

## Implications

A negative association for the union can coexist with insignificant individual Tier-2 coefficients: the union is a different regressor pooling across types of actions and imposing a common any-action contrast. Six separate coefficients answer different questions and can have different identifying variation and precision. This diagnostic does not establish which component creates the aggregate signal.

The old/new extraction discrepancy persists even when both use the same explicit six-action definition. Compared with the old union, new V1 changes 443 company-years (244 from 0 to 1; 199 from 1 to 0); V2 changes 448 (244 and 204). Within-company correlations are 0.629 and 0.621 respectively. Further validation should therefore focus on the underlying action labels and timing on these changed company-years, not only broad-only S1 labels.

All p-values are unadjusted exploratory diagnostics following earlier searches. Similar point estimates are not a formal statistical equality test. The union is still based on model labels and the original broad taxonomy (including energy efficiency and onsite generation), not human-validated direct-emissions interventions.

## Outputs

- regressions.csv: broad, union and group coefficients for joint-background and separate specifications, including mild-filter checks.
- classification_counts.csv: prevalence, firms and switchers for all definitions/categories.
- company_year_comparison.csv: lagged broad S1, all six action flags, union and disagreement categories for every run/sample observation.
- methods.json: construction and estimation settings.
