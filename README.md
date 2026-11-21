# carbontax

LLM-based extraction of corporate carbon-reduction measures from sustainability-report
PDFs, classified into a sourced two-tier taxonomy (GHG Protocol boundaries × IPCC AR6
WGIII mitigation options), to be linked to firm-level emission outcomes. US-exclusive sample.

This repo covers the **taxonomy + extraction** layer. The current ("v2") approach runs a
single combined LLM call per text chunk; the earlier two-call approach is archived under
[`legacy/`](legacy/README.md).

## Layout

```
src/carbontax/            installed package (editable)
├── taxonomy.py           SINGLE SOURCE OF TRUTH — measures, schema, prompt (v2)
├── schemas.py            generic LLM call schemas (filter, summary)
├── utils/
│   ├── logger.py         Logger class
│   └── llm.py            LLMWrapper (OpenAI/Gemini), DEFAULT_MODELS
├── acquire/              get raw data
│   ├── tokens.py         S&P CIQ token refresh
│   ├── pdfs.py           search + download filing PDFs
│   └── mapping.py        build company↔filing mapping CSV
├── chunking/             PDF → filtered text chunks → reference parquet
│   ├── pdf_parser.py     PDF → cleaned text blocks
│   ├── splitter.py       recursive token-window chunker
│   ├── filter.py         keyword / LLM relevance filter
│   └── pipeline.py       orchestrates the above → ref parquet
├── extraction/           chunks → batch → OpenAI → parsed CSV
│   ├── build_batch.py    ref parquet → combined-call batch JSONL
│   ├── run_batch.py      upload + submit batch
│   └── parse_output.py   batch output → flat analysis CSV
└── analysis/
    └── compare.py        per-measure adoption-rate delta (v2 vs v1)

config/pilot.yaml         which companies to chunk for the pilot
legacy/                   frozen v1 two-call implementation (see legacy/README.md)
```

The measure list lives in `taxonomy.py` **only**; the prompt and JSON schema both derive
from it. Never hardcode measures elsewhere — prompt/schema drift is the main failure mode.

## Setup

```bash
uv pip install -e .       # registers the carbontax-* console scripts
```

Requires `OPENAI_API_KEY` in `.env` (and S&P CIQ credentials for acquisition).

## Pipeline

Run from the repo root. Shared data locations live in the `data:` section of
`config/run.yaml`, split into `input:` (external files, e.g. `data/input/company.csv`,
the raw S&P CIQ company-universe export produced outside this repo) and `output:`
(everything the pipeline writes, under `data/output/`).

| Step | Command | In → Out |
|------|---------|----------|
| 1. Acquire PDFs | `carbontax-acquire` | CIQ API → `data/output/sustain_reports_pdfs/*.pdf`, `data/output/intermed/*/fileids.csv` |
| 2. Build mapping | `carbontax-mapping` | `data/output/intermed/` → `data/output/ciq_filing_mapping/company_esgfiling_mapping.csv` |
| 3. Chunk | `carbontax-chunk config/pilot.yaml` | PDFs → `to_batch_pilot/batch_ref.parquet` |
| 4. Build batch | `carbontax-build` | ref parquet → `to_batch_pilot/batch.jsonl` |
| 5. Submit | `carbontax-run` | JSONL → OpenAI batch (24h window) |
| 6. Parse | `carbontax-parse` | batch output → `output/parsed_v2_combined.csv` |
| 7. Compare | `carbontax-compare` | v1 vs v2 → `output/compare_v1_v2.csv` |

Each script is also runnable as a module, e.g. `python -m carbontax.extraction.build_batch --help`.

## v2 extraction design (one combined call per chunk)

- **One call** fills Tier-1 buckets, Tier-2 measures, and governance flags together — no
  Tier-1 gate that can misfire before Tier-2 runs.
- **Flat schema**: measures are bare booleans plus a single `evidence[]` array (populated
  only for `true` measures). This keeps the schema at ~46 properties, under OpenAI's
  100-property structured-output limit (per-measure `{adopted,quote,page}` objects would
  blow past it at ~160).
- **Tradeoff**: Tier-1 and Tier-2 are no longer independent, so the v1 Tier1↔Tier2
  agreement check is gone. `carbontax-compare` measures any per-measure adoption-rate
  drift (v2 − v1) on the same chunk set as the attention-degradation check.

See [`legacy/README.md`](legacy/README.md) for the full v1→v2 diff.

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
