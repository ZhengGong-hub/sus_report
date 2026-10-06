# Stage 5 — regression

Every run produces two versions automatically, without a YAML switch:

- `pooled`: all eligible dummies in a family enter jointly, as before.
- `separate`: one regression per eligible dummy, retaining the same controls and fixed effects.

Within each specification, both versions use the same complete-case sample, winsorization
cutoffs and switcher/variance filters. Separate results include `model_dummy` to identify
which regression each coefficient (including repeated control terms) belongs to.
Each separate model has its own R², standard errors and sample audit; the combined plot
shows the dummy coefficient from each model, not a joint model.

Graphs end in `w1__lag0_pooled.png` and `w1__lag0_separate.png` (and corresponding windows/lags).
Each existing table folder contains `results_pooled.csv`, `results_separate.csv`,
`summary_pooled.md`, and `summary_separate.md`. The combined `regression/results.csv`
includes both modes in `regression_mode`; `regression/summary.md` links to both overview summaries.
Earlier unsuffixed artifacts are historical and are not refreshed.

1. Run `carbontax-panel` → get `batch_folder/<run>/regression/panel.csv`, one row per
   (company, year, window): adoption dummies (`_any`) and chunk shares (`_share`) for every
   flag, plus exposure controls (`n_filings`, `n_years`, `n_chunks`, `chunk_tokens`, `total_pages`).
   In: `batch_folder/<run>/parsed_aggregated_batch_output.csv` and
   `data/output/ciq_filing_mapping/company_esgfiling_mapping.csv`, and the configured Trucost CSV.
   Every unique Trucost company–fiscal-year is retained once per window. Report
   measures are left-joined onto this backbone; missing report content leaves measures and
   exposure controls missing, never zero. Matched reports take the Trucost fiscal year;
   unmatched reports retain the calendar year of `year_from` and still contribute measures.
   `n_unmatched_filings` and `has_unmatched_reports` identify their contribution per window.
   `report_measures_eligible` preserves the original matching rule: a source year with reports
   needs at least one date-matched report; a pooled gap year needs a match elsewhere for the
   firm. Missing report content is never eligible. Regression checks this flag at t-lag,
   alongside that year's measures and controls, without requiring a report at outcome year t.
   Mixed matched/unmatched reports retain their original dummies and chunk counts.
   Set `regression.panel.strict_report_date_match: true` and rebuild for a separate
   robustness check excluding unmatched reports; the default is false.
   Backward windows can extend past the last report, within the configured window length.
2. Run `carbontax-regress` → get `regression/results.csv` and `regression/summary.md`: two
   pyfixest regressions, `ln(absolute)` and `ln(intensity)` on all 30 `tier2_*_any` dummies
   with firm + year FE and SEs clustered on the firm. In: `regression/panel.csv`.

`regression.specs.fixed_effects` can select sets separately for each transformation:

```yaml
sector_mapping_csv: data/input/ciq_simple_industries_by_sector.csv
fixed_effects:
  log:
    - [companyid, sector_year]
  delta_log:
    - [sector_year]
```

`log` is the existing name for log levels. Mapping keys must match `outcome_transform`.
The original list syntax remains supported and applies the same sets to all transformations.
Each transformation can list multiple sets; `[]` as a set means no fixed effects.
With the configuration above, the company-FE switcher threshold and singleton removal
apply to log levels; delta-log specifications retain their existing sector-year effects.

Sector names are mapped from the existing panel's `simpleindustry` descriptions when
regressions load; no panel rebuild is needed. Unmapped industries are logged and excluded
only from specifications using sector FE. `[sector, year]` absorbs separate sector and year
effects. `[sector_year]` absorbs one effect per sector–year combination, allowing each
sector its own annual shocks. `[companyid, sector_year]` additionally absorbs company
effects; a separate year FE is already covered by the sector–year effects. Interactions
use the outcome year even when regressors are lagged. `cluster` remains independently configurable.
The `min_switchers` filter applies only to specifications containing company FE.

Use `outcome_transform: [log, delta_log]` to estimate both levels in logs and annual
log changes for every configured specification. A single value (e.g. `log`) still works.
Results include a `transform` column; individual folders and summary columns identify
both the transformation and the exact FE set. `delta_log` requires previous-year
outcome columns in the panel and can use a smaller sample than `log`.

All specifications default to 1% winsorization in each tail (`winsorization_tail: 0.01`).
The default `winsorization_scope: outcome` caps the dependent variable after transformation:
log outcomes for `log`, annual log changes for `delta_log`, raw outcomes for `level`.
Quantiles are pooled across each specification's complete-case sample, before fixed-effect
singleton removal; rows are capped rather than trimmed. The saved panel is unchanged.
Use `continuous` to also cap non-binary controls, or a tail of zero to disable winsorization.
Binary dummies and fixed-effect identifiers are never capped. Results record settings and
per-variable cutoffs/counts in `winsorization_audit`; summaries and plots label the setting.

Each specification's `summary.md` ends with a concise sample audit. A sentence above the table gives retained report counts
and their aggregation into window-1 firm-years with observed measures. The table starts with all Trucost firm-years, outcome availability, log eligibility,
lag availability, complete cases, and final estimation sample. Counts include companies.
Outcomes are never blanked because a report is absent or fails date matching. Lagged report
variables come from the full selected-window panel by exact fiscal-year arithmetic,
independently of prior outcome eligibility. Each lag remains a separate specification:
lag 1 needs measures at t-1, but does not require a report at outcome year t.
The sequential counts are also stored as JSON in the results CSV's `sample_audit` column.

Each regression run also writes PNG coefficient plots under `regression/results/graphs/`.
One plot per family, outcome, transformation, window, lag and regression mode overlays the fixed-effect
models, with distinct markers/colors, sample counts, model settings, and estimator-provided
95% confidence intervals (thin outer lines) and 90% intervals (thick inner lines), with
an interval legend. Both are pointwise intervals computed by the estimator using the model's
inference settings. CSV columns `ci_low`/`ci_high` remain 95%; `ci90_low`/`ci90_high` store 90%.
Measure coefficients are plotted together; controls are included
in estimation and named in the caption. Filenames include every grouping parameter.

Per-specification `results_<mode>.csv` and `summary_<mode>.md` files live in
`regression/results/tables/<outcome>/<transform>/<family>/w<window>__lag<lag>__fe_<effects>/`; PNG comparisons live alongside in
`regression/results/graphs/`.

Both output trees are grouped by outcome → transformation → regressor family.
Graphs end in `w<window>__lag<lag>_<mode>.png`; tables have one window/lag/FE folder
containing both modes' results and summaries. Earlier outputs with old names are retained
at their existing paths and are not refreshed by new runs.
