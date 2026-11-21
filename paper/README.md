# Paper draft and generated results

Edit `main.tex`, `template.tex` and `sections/*.tex` by hand. The generator never
overwrites these files. Change `template.tex` when a supervisor supplies a style.

The current style is adapted from `Latex template/Template.tex` and its rendered
reference: 12-point serif text, US Letter paper, one-inch margins, a separate
title/abstract page with JEL and keyword placeholders, double-spaced narrative,
and numbered figures with bold labels and explanatory notes. Figures and their
notes are single-spaced for readability. The title page is unnumbered; the body
starts at page 1 after a Roman-numbered contents page immediately following the
title page. The original `Latex template/` directory is untouched.

Document order: title/abstract, contents, Introduction, Relevant literature,
Data and processing, Empirical strategy, Regression results, Discussion and
limitations, Conclusion. `sections/data_methods.tex` owns data sources, report
processing and panel construction; generated `paper_data.tex` supplies the saved
financial-control settings. `sections/empirical_strategy.tex` and generated
`paper_methods.tex` describe estimation. Figure-reading notes and all regression
figures belong to `paper_results.tex`. Contents entries correspond to real visible
section headings, not hidden per-outcome navigation entries.
Within Regression results, each outcome is a numbered subsection and each
family/lag/action-measure setup is a numbered subsubsection. Log level and change
in log remain paired within that setup. The reading guide is unnumbered so the
numbered result subsections correspond only to outcome variables.

Deliberate retained features: wide portrait charts, an in-paper generated results
section, navigation contents, and the generation timestamp watermark/footer.
Example authors, acknowledgments, FX figures/tables and bibliography entries are
not copied into the research content. `jf.bst` is copied unchanged for future
Journal of Finance-style references; add verified entries to `references.bib`
and enable the bibliography command in `main.tex` when needed (then run BibTeX).

From the repository root, run:

```sh
.venv/bin/python -m carbontax.regression.paper_report
```

This rebuilds the paper from saved regression results without fitting any models.
Every successful regression run also invokes the report builder automatically.
Requires `pdflatex` on PATH (MacTeX/TeX Live) and the existing Python dependencies.
Compilation failures raise an error while retaining CSVs, tables and plots; the
previous successfully compiled PDF is not replaced by a failed build.

Generated files live under `batch_folder/<run>/regression/results/`:

- `regression_results.pdf`: the complete draft including its generated results section.
- `paper_data.tex`, `paper_methods.tex`, `paper_results.tex`: generated LaTeX, not handwritten prose.
- `paper_figures/`: vector overlays, pooled blue and separate red.
- `paper_manifest.json`: source hash, included specifications and figure paths.
- `paper_build/`: compilation logs and intermediate files.

The PDF selects window 1, lag 1 only, and tier1, tier2 and scope_matched.
Log level (left) and change in log (right) are paired on a single portrait figure,
retaining each transformation's own fixed effects and sample. Each transformation
must have at most one FE specification; ambiguous pairings raise an error.
Charts use shared x-axis limits, one y-label column and one legend. Each panel reports
its own sample sizes. Filtered/absorbed terms have no point estimate, never a zero;
rows missing both series are marked `not estimated`. The PDF contains graphs only,
not coefficient tables. Full estimates and per-model R-squared remain in the
separate CSV and Markdown tables. No shared R-squared is assigned to separate models.

All paired charts use a wider 8.5-inch canvas with a fixed label-column allowance.
The PDF centers them at up to 118% of text width (subject to the page-height cap),
giving both transformation panels more room while keeping portrait pages and shared labels.

The PDF currently includes **Dummy** results only, one figure per outcome/family.
Both share-based versions are omitted from the PDF, not deleted from the saved
results, tables or graphs. `REPORT_ACTION_MEASURES` in the report builder controls
this presentation-only selection. Dummy coefficients represent 0-to-1 changes.
Rows are ordered by lag-1 log-level dummy mean coefficients across modes, then
remaining taxonomy measures. Both transformation panels retain that ordering.

The regression runner checks exact observation identities and winsorization
cutoffs across estimable encodings/modes and writes `action_measure_sample_audit.csv`
next to `results.csv`. These checks compare encodings within a transformation,
not the different samples for log level versus change in log. The active config
now uses `lags: [1]`. Earlier lag-0 results on disk are preserved but excluded from
the PDF; no re-estimation is needed to rebuild it from existing lag-1 results.

Each build stamps every page with its generation timestamp (YYYY-MM-DD HH:MM,
Europe/Zurich with CET/CEST), both as a light watermark and a readable footer.
This is the PDF generation time, not the time the regressions were estimated.
The exact build time and timezone are recorded in `paper_manifest.json`.

For manual compilation, use `pdflatex -output-directory=... paper/main.tex` from
the repository root, twice for navigation. The default ResultsRoot is test_trucost;
the Python builder sets it to the selected run automatically.
