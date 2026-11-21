# Exploratory S1 filter sensitivity

Completed 4 November 2026. No production data/configurations were changed and no code was committed or pushed. The temporary analysis script is outside the repository.

## Main finding

No new-run estimate was negative and significant at 5% in any estimated grid cell, including the thin samples. New V1 minimum unadjusted p = 0.1796; new V2 minimum p = 0.0580. Filtering does not restore the original significant relationship.

## Design

49 combinations per run: size percentile cutoffs 0, 10, 25, 50, 75, 90, 95, crossed with at least 2, 3, 4, 5, 6, 7, 8 distinct usable company-years. Percentile 0 retains all firms; percentile 75 retains the top quarter. Percentile cutoffs are fixed among the 1,186 baseline companies, not recalculated after the history filter. History counts need not be consecutive years.

Size is the maximum observed Log Market Cap factor through December 2025 (source observations available from 2008). IID 01 is preferred at each company-date, matching the existing factor-control resolution rule; missing values are not imputed for selection. This is a retrospective peak-size screen: it can use information later than earlier regression years. Units/currency comparability have not been independently verified; rankings use the supplied factor, not a USD threshold or a confirmed lifetime market peak.

The regression is the original joint Tier-1 dummy specification for log Scope 1 emissions intensity with one-year-lagged actions, company/year fixed effects and firm-clustered CRV1 standard errors. Non-S1 inputs retain each run's own original values. Common samples are identical across all three runs at every cell. Outcome winsorization uses fixed 1st/99th-percentile cutoffs from the full common complete-case sample; no re-winsorization or control/lag tuning within grid cells. Baseline coefficients and p-values reproduce the previous common-sample audit.

There are 147 planned cells: 144 estimated and 3 skipped. Top 5% with at least 8 years leaves fewer than 10 companies and is skipped for every run. Of the 48 estimated cells per run, 11 have fewer than 30 firms or fewer than 30 S1-switching firms and are flagged thin. Thin estimates retain the fixed regressor list (apart from estimator collinearity removal), rather than silently changing the specification. All estimates and flags are included in the CSV.

## Selected comparisons

| Size retained | Minimum years | Firms | Observations | Old coefficient (p) | New V1 coefficient (p) | New V2 coefficient (p) |
|---|---:|---:|---:|---:|---:|---:|
| All | 2 | 1186 | 4791 | -0.0804 (0.0328) | +0.0236 (0.5570) | +0.0174 (0.6614) |
| All | 4 | 618 | 3372 | -0.0768 (0.0881) | +0.0312 (0.5224) | +0.0272 (0.5637) |
| All | 6 | 241 | 1721 | -0.1273 (0.0218) | -0.0114 (0.8674) | -0.0041 (0.9509) |
| All | 8 | 80 | 685 | -0.2647 (0.0034) | -0.0745 (0.4317) | -0.1104 (0.1973) |
| Top 50% | 2 | 593 | 2742 | -0.0679 (0.1511) | -0.0480 (0.3536) | -0.0574 (0.2624) |
| Top 25% | 2 | 297 | 1478 | -0.0519 (0.3892) | -0.0688 (0.2283) | -0.0537 (0.3241) |
| Top 10% | 2 | 119 | 597 | +0.0316 (0.7283) | -0.0566 (0.4232) | -0.0451 (0.4616) |
| Top 25% | 5 | 145 | 984 | -0.0434 (0.5734) | -0.0997 (0.1796) | -0.0990 (0.1363) |
| Top 50% | 8 | 67 | 577 | -0.2506 (0.0062) | -0.1263 (0.1808) | -0.1606 (0.0580) |

## Interpretation

1. Longer histories strengthen the old-run association substantially. With no size exclusion and at least 8 years, the old coefficient is -0.2647 (p=0.0034), but new V1 is -0.0745 (p=0.4317) and V2 is -0.1104 (p=0.1974).
2. Excluding smaller firms often turns the new-run coefficients negative. With the top half retained and at least 2 years, V1 is -0.0480 and V2 -0.0574, but neither is significant. The pattern is not monotonic across every cutoff.
3. The closest new-run result is V2, top half and at least 8 years: coefficient -0.1606, p=0.0580, 577 observations, 67 firms and 31 S1 switchers. Its paired V1 estimate has p=0.1808. This is an isolated exploratory near-threshold result, not replicated 5% significance.
4. No estimate in any run survives Holm correction across its 49 planned tests at 5%; p_holm_49 is included as a conservative multiplicity check. The grid cells overlap strongly, and selecting a preferred cutoff after inspecting p-values cannot provide a confirmatory result.
5. These filters change the companies and calendar-year mix, not just data quality. They do not demonstrate a causal size/history interaction or validate the action taxonomy. The evidence remains consistent with extraction differences being the central issue.

Files: grid_results.csv contains all coefficients, 95%/90% intervals, unadjusted/adjusted p-values, samples, S1 switchers and thin-cell flags; coefficient_grid.png displays every coefficient; methods.json records the exact design; company_filter_values.csv contains the two filter values.
