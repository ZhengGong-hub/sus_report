# carbontax

Extract corporate climate-mitigation actions from sustainability reports and relate them to firm-level emissions outcomes.

## Run IDs and extraction definitions

Run configurations live in `config/`; outputs live in `batch_folder/<run_name>/`.
`test_trucost`, `trucost_v1` and `trucost_v2` use the frozen **legacy** definition.
`trucost_v3` selects **source_aligned**, currently a draft that cannot be submitted through the configured pipeline.

- [Definitions and reproducibility](src/carbontax/definitions/README.md)
- [Source-aligned prompt, schema and coding guide](src/carbontax/definitions/source_aligned/README.md)
- Legacy definitions: `src/carbontax/definitions/legacy/`; exact prompts/schemas recovered from historical requests.

Legacy outputs Tier-1/Tier-2/governance booleans. Source-aligned proposes an `actions` list with `tier1`, `tier2`, `actor`, `implementation` and `source_type`. Its production parser and panel/report integration remain outstanding. `carbontax.taxonomy` is a legacy compatibility module, not the place to edit new definitions.

## Layout

```text
src/carbontax/
  definitions/           frozen legacy and draft source-aligned assets; registry
  postprocessing/        definition-specific parsing (legacy implemented)
  acquire_pdfs/          PDF acquisition and filing mapping
  prepare_batch_input/   PDF parsing, chunking, filtering and request preparation
  openai_batch/          submission, status, download and parsing
  analysis/              review workbook
  regression/            panels, estimation and reports
config/                  run YAMLs
batch_folder/            run-specific artifacts (not version-controlled)
data/                    source inputs and acquisition outputs
output/                  diagnostics and local preservation archives
```

## Setup and pipeline

Install the package in a virtual environment using `uv pip install -e .`. API stages require credentials; local tests and processing saved responses do not require model calls.

Run stages from the repository root. Select the intended YAML through the stage's `CONFIG_PATH`; the batch-stage switch is in `src/carbontax/openai_batch/__init__.py`. Current entry points do not accept a config-path CLI argument. Check the selected run before executing: several defaults point to `run_test_trucost.yaml`, not V2 or V3.

| Stage | Console command |
|---|---|
| Acquire PDFs | `carbontax-acquire` |
| Build filing mapping | `carbontax-mapping` |
| Chunk and prepare requests locally | `carbontax-prepare` |
| Submit paid batch jobs | `carbontax-submit` |
| Check batch status | `carbontax-status` |
| Download and parse | `carbontax-download-and-parse` |
| Review workbook | `carbontax-report` |
| Build company-year panel | `carbontax-panel` |
| Run regressions | `carbontax-regress` |
| Rebuild paper report | `carbontax-paper` |

Newly prepared runs save definition/settings/source snapshots. Preparation refuses to overwrite existing request shards: use a new run ID. Historical responses, not a fresh model invocation, are the record for exact label reproduction.

## Local checks

```sh
.venv/bin/python -m unittest discover -s tests
```

Tests include legacy request compatibility, snapshot protection and source-aligned draft consistency. They do not submit a model batch or establish extraction accuracy.

### Action measures and regression reports

The panel includes both continuous action measures for every flag:
`<flag>_share_total_chunk` divides action-positive chunks by all report chunks;
`<flag>_share_filtered_chunk` divides them by the retained keyword-filtered chunks
in the parsed data. Both pool numerator and denominator across reports in the
company-year/window before division. These count action-positive chunks, not word
occurrences. Missing report measures stay missing. The legacy `<flag>_share`
remains an alias selected by `regression.panel.share_denominator`.
Regressions retain the configured dummy grid and automatically add both explicit
share versions for window 1, lags 0/1, in pooled and separate models. Shares enter
as share/0.1: coefficients and intervals are per 10-percentage-point increase.
Controls, FE, firm clustering and outcome winsorization are unchanged. The
company-FE variation filter counts firms whose selected variable changes, so a
varying share can qualify even when the dummy is always one. Exact sample identity
and cutoffs across estimable versions are verified in
`regression/action_measure_sample_audit.csv`.
Dummy graph/table paths stay unchanged. Share graphs use a `share_total_chunk/`
or `share_filtered_chunk/` subfolder under the family; share tables use those
subfolders under the specification. Filenames remain `w1__lag0_pooled.png`,
`results_pooled.csv`, etc. The combined results CSV identifies `action_measure`
and `action_unit`; `model_dummy` is retained as the model identifier for shares too.

The editable LaTeX draft lives in [`paper/`](paper/README.md). Regressions now also
build `results/regression_results.pdf`: window 1, lag 1, log level/change in log paired panels, pooled/separate overlays
(graphs only; coefficient tables remain separate). Rebuild only the draft from saved estimates with
`.venv/bin/python -m carbontax.regression.paper_report` (requires `pdflatex`).

### Prior-year financial controls

`regression.specs.factor_controls` optionally selects financial controls by the names in
`data/input/control_factor_lookup.csv` (factor ID, readable name, formula column name).
All selected controls enter both pooled and separate models, alongside `controls`.
The panel's `year` is Trucost **fiscalyear**, not a reclassification to calendar years.
For outcome year 2017, the configured `two_years_prior_calendar_year_end` cutoff is 2015-12-31,
even for a non-December fiscal-year end. Report `window` and `lag` do not change this cutoff.

Values are matched by COMPANYID and factor, backward only, with an inclusive configurable
90-day tolerance. The legacy `previous_calendar_year_end` option remains available for year−1.
At each company/date/factor, IID `01` wins; if absent, the first source
CSV row wins. Duplicate IID `01` rows also use the first source row. Resolve securities
before dropping missing values: a missing preferred-security value leads to looking further
back, not substituting another security on that date. No interpolation or future values
are used. After this matching, remaining missing values automatically receive the factor's
same-cutoff cross-company mean, with equal weights over unique company-years in the full
Trucost panel (before window expansion or outcome/report filtering). Each factor also has
a missingness indicator included in pooled and separate regressions; indicators are never
winsorized. This fallback is automatic, not a YAML option. If a cutoff has no valid donors,
values remain missing and a warning is logged; no future-year mean or zero is substituted.

Factors use their supplied units (already-logged factors are not logged again). The existing
`winsorization_scope` controls whether only the outcome or also continuous controls are capped.
The source ASOFDATE is treated as the observation date; this does not by itself establish
historical publication availability or eliminate revisions in the supplied data.

Regression runs attach factors in memory without changing `panel.csv` or its row count.
Beside that panel, `factor_controls.csv` records each annual value, source date, age, IID,
pre-imputation value, same-cutoff mean and imputation indicator (source dates/IIDs remain
blank for imputed values);
`factor_control_coverage.csv` reports full-panel match coverage; `factor_control_settings.json`
records settings and the lookup used. Model summaries record sequential sample losses.
