# Expanded S1 filter sensitivity

Completed 4 November 2026. Full Cartesian grid, with regressions run only after verifying at least 500 retained firms. No production data/configurations changed; no code committed or pushed.

## Coverage

12 size-retention levels (100%, 95%, 90%, 85%, 80%, 75%, 70%, 60%, 50%, 25%, 10%, 5%) x 7 minimum-history requirements (2–8 years) x 13 starting outcome years (2013–2025), ending in 2025. This is 1,092 planned combinations per run. Of these, 228 qualify and 864 are excluded by the 500-firm rule. All three extraction runs were estimated on every qualifying combination: 684 fits, each with at least 500 firms. Each run has 228 distinct estimation samples.

History is recalculated within the selected outcome-year period and counts distinct usable years, not necessarily consecutive. The one-year report lag is unchanged; a report can precede the starting outcome year. Singleton removal occurs before the firm-count gate and the actual estimator firm count is checked again. All runs have identical sample hashes within each combination.

Size percentiles are fixed among the original 1,186 companies, using their highest observed Log Market Cap factor through 2025. Thresholds are not recalculated after year/history restrictions. This remains a retrospective size proxy, not a USD threshold; underlying unit/currency comparability has not been independently verified. It may use future valuation information relative to early outcome years.

The original joint Tier-1 specification, run-specific controls, one-year lag, company/year fixed effects, firm-clustered CRV1 inference and full-common-sample outcome winsorization cutoffs are held fixed.

## Results

| Run | Estimated combinations | Negative, p < .05 | Negative, p < .10 | Lowest unadjusted p |
|---|---:|---:|---:|---:|
| Old run | 228 | 49 | 85 | 0.016931 |
| New run V1 | 228 | 2 | 4 | 0.021719 |
| New run V2 | 228 | 4 | 7 | 0.006691 |

The expanded grid finds a localized negative association in both new runs when starting in 2021 and retaining the top 60%, with minimum histories of either 2 or 3 years. No estimated specification survives Holm correction across the 228 tested specifications within its run (all adjusted p-values are 1). These overlapping, selected specifications are exploratory, not independent replications or confirmatory evidence.

## Selected cells and neighbors

| Start | Retained | Min years | Firms | Observations | Old coefficient (p) | New V1 coefficient (p) | New V2 coefficient (p) |
|---|---:|---:|---:|---:|---:|---:|---:|
| 2013 | 60% | 2 | 712 | 3214 | -0.0759 (0.1152) | -0.0584 (0.2333) | -0.0663 (0.1753) |
| 2020 | 60% | 2 | 700 | 2626 | -0.0198 (0.7075) | -0.0840 (0.0541) | -0.0909 (0.0358) |
| 2021 | 60% | 2 | 690 | 2321 | -0.0289 (0.6374) | -0.1087 (0.0217) | -0.1270 (0.0067) |
| 2021 | 60% | 3 | 564 | 2069 | -0.0420 (0.5305) | -0.1111 (0.0322) | -0.1243 (0.0115) |
| 2022 | 60% | 2 | 662 | 1849 | +0.0083 (0.8324) | -0.0381 (0.2892) | -0.0425 (0.2335) |
| 2021 | 50% | 2 | 576 | 1947 | -0.0059 (0.9059) | -0.0673 (0.1397) | -0.0947 (0.0237) |
| 2021 | 70% | 2 | 799 | 2645 | -0.0641 (0.2667) | -0.0439 (0.3630) | -0.0582 (0.2337) |
| 2021 | 80% | 2 | 911 | 2985 | -0.0482 (0.3631) | -0.0080 (0.8648) | -0.0146 (0.7609) |
| 2021 | 90% | 2 | 1025 | 3307 | -0.0543 (0.2718) | -0.0091 (0.8360) | -0.0134 (0.7601) |
| 2021 | 95% | 2 | 1078 | 3453 | -0.0439 (0.3582) | +0.0103 (0.8087) | +0.0054 (0.8991) |

## Interpretation

The new-run result changes when both calendar coverage and size selection change. For top 60% / at least 2 years, new V2 p-values move from 0.175 in the full period to 0.036 starting in 2020, 0.0067 starting in 2021, and 0.234 starting in 2022. New V1 is significant only at the 2021 start (p=0.0217).

The 2021 result is size-sensitive: retaining top 70% gives new V1/V2 p=0.363/0.234; top 80%, 90% and 95% show near-zero coefficients. Top 50% preserves 5% significance only for V2. Therefore there is a limited neighboring pattern around 2020–2021 and larger firms, but no broad stable result across size and time cutoffs. This does not identify a causal size/time effect or establish a structural break.

With the 500-firm requirement, no minimum-history threshold of 5 or more qualifies. Retaining only top 25%, 10% or 5% also never qualifies, and starting in 2024 or 2025 leaves insufficient firms with at least 2 usable years. These combinations are recorded as exclusions rather than silently omitted.

A useful follow-up would compare the firms and years entering/leaving the 2020–2022, top-50%–70% samples and their S1 transitions, rather than further narrowing thresholds to minimize p-values. Any substantive hypothesis suggested by this search needs separate validation.

## Files

- grid_results.csv: all 3,276 planned run-specific rows, including excluded combinations; coefficients, intervals, sample sizes, switchers, raw and adjusted p-values for estimates.
- all_combinations.csv: 1,092 sample-selection combinations and firm counts, before repeating across runs.
- methods.json: exact settings and thresholds.
- Three *_grid.png files: every eligible combination, by extraction run. Grey cells were not estimated; globally ineligible dimensions are stated in each figure.
