# Mild filtering sensitivity

Completed 4 November 2026. No production files were changed and no code committed or pushed.

## Requested grid

Retain top 90%, 95%, or 100% by observed peak Log Market Cap; minimum usable years 1 (no explicit history filter), 2, or 3; starting outcome year 2010, 2011, 2012, or 2013; end year 2025. Full Cartesian product: 36 combinations per run, 108 regression fits across old, new V1 and new V2. Every estimate retained at least 833 firms, exceeding the requested 500-firm floor.

## Why there are only six distinct samples per run

The raw panels contain earlier years, but the existing common regression sample after report lag/eligibility, outcome/control availability and fixed-effect singleton removal starts in 2013. Moving the lower bound from 2010 to 2013 therefore does not add or remove usable observations. No regression eligibility or missing-data rules were relaxed.

Minimum one usable year means no explicit history restriction. Company fixed effects still remove one-observation firms, so minimum one and minimum two produce identical effective samples. These equalities were verified using sample hashes and all requested combinations were fitted. There are six distinct specifications per run, not 36 independent pieces of evidence.

## Results

Each entry is coefficient (unadjusted p-value). The rows apply to all four requested starting years.

| Retained by size | Minimum usable years | Firms | Observations | Old run | New V1 | New V2 |
|---|---|---:|---:|---:|---:|---:|
| 100% | 1 or 2 | 1186 | 4791 | -0.0804 (0.0328) | +0.0236 (0.5570) | +0.0174 (0.6614) |
| 100% | 3 | 901 | 4221 | -0.0810 (0.0429) | +0.0254 (0.5625) | +0.0256 (0.5486) |
| 95% | 1 or 2 | 1126 | 4611 | -0.0816 (0.0379) | +0.0280 (0.4969) | +0.0199 (0.6276) |
| 95% | 3 | 865 | 4089 | -0.0827 (0.0480) | +0.0319 (0.4758) | +0.0294 (0.5034) |
| 90% | 1 or 2 | 1067 | 4429 | -0.0878 (0.0306) | +0.0160 (0.7051) | +0.0136 (0.7478) |
| 90% | 3 | 833 | 3961 | -0.0869 (0.0437) | +0.0195 (0.6676) | +0.0218 (0.6262) |

The old-run coefficient remains negative and significant at the unadjusted 5% level in all six distinct samples. Both new-run coefficients remain positive in every sample, with p-values between 0.476 and 0.705 for V1 and between 0.503 and 0.748 for V2. These mild exclusions do not restore the new-run negative association.

## Fixed methodology and interpretation

Same joint Tier-1 log Scope 1 intensity regression with a one-year action lag, company/year fixed effects and firm-clustered CRV1 standard errors. Original run-specific regressors/controls and full-common-sample outcome winsorization cutoffs remain fixed. Effective samples are identical across extraction versions within each combination.

Size uses maximum finite observed factor 38 through 2025, preferring IID 01 at each company-date; no imputation for size selection. Percentiles are fixed among the baseline 1,186 companies. This is a retrospective factor ranking, not a verified USD threshold; underlying currency/unit comparability has not been independently verified. Minimum-history counts are distinct usable years, not necessarily consecutive.

All p-values in the table are unadjusted exploratory results. The CSV additionally provides Holm adjustments across the six distinct samples per run, and retains the more conservative adjustment across the 36 nominal grid cells. No estimate survives the six-test adjustment at 5%. This is a sensitivity analysis, not an independent replication or proof that old labels are correct.

Files: grid_results.csv contains all 108 fitted rows with confidence intervals, p-values, sample hashes and switcher counts; all_combinations.csv contains all 36 filters; distinct_sample_comparison.csv condenses the six unique samples; methods.json records the configuration.
