"""Regressor: company-year panel → one two-way FE regression per configured outcome, as one tidy table."""

from __future__ import annotations

import json
import logging
import os

import numpy as np
import pandas as pd

from carbontax.paths import (panel_csv, regression_results_csv, regression_results_dir,
                             regression_spec_dir, regression_summary_md, regression_tables_dir)
from carbontax.regression.estimator import count_switchers, fe_ols, sample_hash
from carbontax.regression.action_measures import ACTION_MEASURES, action_terms, measures_for_cell
from carbontax.regression.factor_controls import FactorControls
from carbontax.regression.outcomes import TOTAL_REVENUE
from carbontax.definitions.legacy.taxonomy import GOVERNANCE_FLAGS, MEASURE_SCOPE, TIER1_BUCKETS

logger = logging.getLogger(__name__)

CELL = ["companyid", "year"]     # panel key, and the join key the lag merge uses

# what makes one grid cell — and so one row of results.csv, one subfolder, one regression.
# Each outcome transformation is a separate model and output folder.
SPEC_KEYS = ["regressors", "y", "window", "lag", "fe", "transform", "action_measure"]

# outcome transforms. delta_log needs a <col>_prev in the panel — regression.panel.previous_year_extra
# controls which columns get one. It differences away the firm's level, so with company FE also on
# the spec the fixed effect becomes a firm-specific TREND rather than a firm-specific level.
TRANSFORMS = ("log", "level", "delta_log")

# how the dependent variable is written wherever a summary names it
LHS_LABEL = {"log": "ln(y)", "level": "y", "delta_log": "\u0394 ln(y)"}

# how the standard errors are described wherever a summary names them
SE_LABEL = {True: "clustered by firm", False: "heteroskedasticity-robust, NOT clustered"}


def fe_label(fe_cols: list[str]) -> str:
    """How a fixed-effect set is named in results.csv, folder names and summaries."""
    return "+".join(fe_cols) if fe_cols else "none"


def spec_name(fam: str, y_col: str, window: int, lag: int, fe: list[str], transform: str) -> str:
    """Folder name for one grid cell. Every part is already lowercase and underscored."""
    return f"{fam}__{y_col}__{transform}__w{window}__lag{lag}__fe_{fe_label(fe).replace('+', '-')}"

# exposure controls, available to config.controls — an empty list is legal and means the
# dummies and the two fixed effects are the whole model. log_n_chunks matters because a flag
# can only fire in a chunk we sampled; n_years because a pooled window covers more history
# for some cells than others. Every outcome gets the same set: the config names y columns,
# not what kind of quantity they are, so a ratio outcome cannot be handed a different list.
CONTROL_BUILDERS = {
    "log_n_chunks": lambda d: np.log(d.n_chunks),
    "log_revenue": lambda d: np.log(d[TOTAL_REVENUE].where(d[TOTAL_REVENUE] > 0)),
    "n_years": lambda d: d.n_years.astype(float),
    "n_filings": lambda d: d.n_filings.astype(float),
    "filed_this_year": lambda d: d.filed_this_year.astype(float),
}

# which family of adoption dummies goes on the right-hand side, all of it in one regression.
# Exactly one family per run, by config.regressors: tier1 and tier2 measure the same thing at
# different resolutions, so combining them would identify each tier1 bucket off the cells where
# it fires and none of its own tier2 members do — extraction disagreement, not economics.
REGRESSOR_SETS = {
    "tier2": [f"tier2_{m}_any" for m in MEASURE_SCOPE],           # 30 specific measures
    "tier1": [f"tier1_{b}_any" for b in TIER1_BUCKETS],           # 5 scope-level buckets
    "governance": [f"governance_{g}_any" for g in GOVERNANCE_FLAGS],  # 4 commitment flags
}

# families whose flag list depends on which outcome is being estimated, so they cannot be a
# static entry above. scope_matched keeps only the measures that can physically move this y
# (S1 measures for a Scope 1 outcome); scope_mismatched keeps exactly the rest, which is the
# falsification — those measures must NOT move it, and if they do the flags are picking up a
# firm characteristic rather than an abatement channel.
SCOPED_SETS = ("scope_matched", "scope_mismatched")


def flags_for(fam: str, y_col: str, outcome_scope: dict, action_measure="dummy", custom_regressors=None) -> list[str]:
    """Which dummies go on the right-hand side for this family × outcome."""
    if custom_regressors and fam in custom_regressors:
        family = custom_regressors[fam]
        if isinstance(family, dict):  # outcome-scoped family {scope: [flags]}; empty when the outcome has none
            family = family.get(outcome_scope.get(y_col), [])
        return action_terms(family, action_measure)
    if fam not in SCOPED_SETS:
        return action_terms(REGRESSOR_SETS[fam], action_measure)
    matched = [f"tier2_{m}_any" for m, s in MEASURE_SCOPE.items() if s == outcome_scope[y_col]]
    if fam == "scope_matched":
        return action_terms(matched, action_measure)
    return action_terms([f for f in REGRESSOR_SETS["tier2"] if f not in matched], action_measure)


def validate_action_samples(table):
    """Check exact identities, not just equal sample sizes, across estimable encodings."""
    keys = [k for k in SPEC_KEYS if k != "action_measure"]
    checks = ["complete_case_hash", "sample_hash", "n_obs", "n_firms", "winsorization_audit"]
    grouped = table.groupby(keys, sort=False)
    varying = grouped[checks].nunique(dropna=False)
    if varying.gt(1).any(axis=None):
        raise ValueError("Action versions/modes have different samples or winsorization cutoffs: "
                         + str(varying[varying.gt(1).any(axis=1)].index.tolist()))
    audit = grouped[checks].first()
    audit["action_measures"] = grouped.action_measure.agg(lambda x: ";".join(dict.fromkeys(x)))
    audit["n_action_measures"] = grouped.action_measure.nunique()
    audit["samples_equal"] = True
    return audit.reset_index()


def _md_table(frame: pd.DataFrame) -> str:
    # hand-rolled so the package does not need tabulate just to print a few tables
    header = [str(c) for c in frame.columns]
    out = ["| " + " | ".join(header) + " |", "|" + "|".join(["---"] * len(header)) + "|"]
    out += ["| " + " | ".join("" if pd.isna(v) else str(v) for v in row) + " |"
            for row in frame.to_numpy()]
    return "\n".join(out)


def _markdown(wide: pd.DataFrame) -> str:
    """A pivot table (terms down the side, spec values across) as markdown."""
    flat = wide.reset_index()
    flat.columns = [str(wide.index.name or "term")] + [str(c) for c in wide.columns]
    return _md_table(flat)


def winsorize(frame: pd.DataFrame, columns: list[str], tail: float) -> tuple[pd.DataFrame, dict]:
    """Cap each variable at empirical tail quantiles; preserve rows and record cutoffs."""
    out = frame.copy()
    audit = {}
    if tail == 0:
        return out, audit
    for col in columns:
        low, high = out[col].quantile([tail, 1 - tail])
        clipped = (out[col] < low) | (out[col] > high)
        out[col] = out[col].clip(lower=low, upper=high)
        audit[col] = {"lower": float(low), "upper": float(high),
                      "n_capped": int(clipped.sum())}
    return out, audit


class Regressor:
    def __init__(self, run_name: str, section: dict, *, output_dir: str | None = None,
                 families: dict | None = None):
        # families: experiment-defined regressor sets {name: [panel flag, ...]}, used beside REGRESSOR_SETS
        self.custom_regressors = families or {}
        self.report_section = dict(section, custom_regressors=self.custom_regressors)
        # paths.* join run_name under batch_folder/; an absolute path wins that join, so every
        # artifact (panel read, results, tables, report) lands in the experiment directory instead.
        self.run_name = os.path.abspath(output_dir) if output_dir else run_name
        self.sample_start_year = section["sample_start_year"]  # outcome years; null = open-ended
        self.sample_end_year = section["sample_end_year"]
        self.minimum_firms = section["minimum_firms"]
        self.windows = section["window"]
        self.outcomes = section["outcomes"]
        transform = section["outcome_transform"]
        self.outcome_transforms = [transform] if isinstance(transform, str) else transform
        self.regressors = section["regressors"]
        self.outcome_scope = section["outcome_scope"]
        self.lags = section["lags"]
        fixed_effects = section["fixed_effects"]
        self.sector_mapping_csv = section.get("sector_mapping_csv")
        self.controls = section["controls"]
        self.min_switchers = section["min_switchers"]
        self.cluster = section["cluster"]
        self.winsor_tail = section.get("winsorization_tail", 0.01)
        self.winsor_scope = section.get("winsorization_scope", "outcome")
        if not isinstance(self.winsor_tail, (int, float)) or not 0 <= self.winsor_tail < 0.5:
            raise ValueError("winsorization_tail must be a fraction in [0, 0.5)")
        if self.winsor_scope not in ("outcome", "continuous"):
            raise ValueError("winsorization_scope must be outcome or continuous")

        if not isinstance(self.regressors, list) or not self.regressors:
            raise ValueError(f"regressors must be a non-empty list, got {self.regressors!r}")
        unknown = [f for f in self.regressors if f not in REGRESSOR_SETS and f not in SCOPED_SETS and f not in self.custom_regressors]
        if unknown:
            raise ValueError(f"unknown regressors {unknown}; "
                             f"have {sorted(set(REGRESSOR_SETS) | set(SCOPED_SETS))}")
        legal_scopes = set(TIER1_BUCKETS)
        bad_scope = {y: s for y, s in self.outcome_scope.items() if s not in legal_scopes}
        if bad_scope:
            raise ValueError(f"outcome_scope values must be taxonomy scopes {sorted(legal_scopes)}, "
                             f"got {bad_scope}")
        unknown = [c for c in self.controls if c not in CONTROL_BUILDERS]
        if unknown:
            raise ValueError(f"unknown controls {unknown}; have {sorted(CONTROL_BUILDERS)}")
        self.factor_controls = (FactorControls(section["factor_controls"])
                                if section.get("factor_controls") else None)
        self.controls = list(self.controls)
        if self.factor_controls:
            self.controls += self.factor_controls.columns + self.factor_controls.indicators
        if not isinstance(self.outcomes, list) or not self.outcomes:
            raise ValueError(f"outcomes must be a non-empty list of panel columns, got {self.outcomes!r}")
        if not isinstance(self.lags, list) or not self.lags:
            raise ValueError(f"lags must be a non-empty list of whole years, got {self.lags!r}")
        bad = [k for k in self.lags if not isinstance(k, int) or k < 0]
        if bad:
            raise ValueError(f"lags must be non-negative whole years, got {bad}")
        if not isinstance(self.windows, list) or not self.windows:
            raise ValueError(f"window must be a non-empty list of pooling widths, got {self.windows!r}")
        if (not isinstance(self.outcome_transforms, list) or not self.outcome_transforms
                or any(t not in TRANSFORMS for t in self.outcome_transforms)):
            raise ValueError(f"outcome_transform must be a string or non-empty list from {TRANSFORMS}")
        if len(set(self.outcome_transforms)) != len(self.outcome_transforms):
            raise ValueError("outcome_transform must not contain duplicates")
        if isinstance(fixed_effects, dict):
            if set(fixed_effects) != set(self.outcome_transforms):
                raise ValueError("fixed_effects mapping must have exactly the configured "
                                 f"outcome_transform keys: {self.outcome_transforms}")
            self.fixed_effects_by_transform = fixed_effects
        else:
            # Preserve support for the original shared list syntax.
            self.fixed_effects_by_transform = {t: fixed_effects for t in self.outcome_transforms}
        self.fixed_effects = []  # ordered union for sector preparation and plot legends
        for transform, sets in self.fixed_effects_by_transform.items():
            if not isinstance(sets, list) or not sets:
                raise ValueError(f"fixed_effects for {transform} must be a non-empty list of sets")
            seen = set()
            for fe in sets:
                if not isinstance(fe, list) or any(not isinstance(c, str) for c in fe):
                    raise ValueError(f"each fixed-effect set must be a list of column names: {fe!r}")
                if len(set(fe)) != len(fe) or tuple(fe) in seen:
                    raise ValueError(f"duplicate fixed effects for {transform}: {fe!r}")
                seen.add(tuple(fe))
                if fe not in self.fixed_effects:
                    self.fixed_effects.append(fe)

    def run(self) -> pd.DataFrame:
        # CSV carries no dtypes: companyid is an all-digit id that would otherwise come back
        # as int64 and no longer match the string ids everything upstream is keyed on
        panel = pd.read_csv(panel_csv(self.run_name), dtype={"companyid": "string"}, low_memory=False)
        if any(c in {"sector", "sector_year"} for fe in self.fixed_effects for c in fe):
            panel = self._add_sector(panel)
        absent = [c for c in self.outcomes if c not in panel.columns]
        if absent:
            raise KeyError(f"outcome columns absent from the panel: {absent}")
        if self.factor_controls:
            panel, annual, coverage = self.factor_controls.attach(panel)
            root = os.path.dirname(panel_csv(self.run_name))
            annual.to_csv(os.path.join(root, "factor_controls.csv"), index=False)
            coverage.to_csv(os.path.join(root, "factor_control_coverage.csv"), index=False)
            with open(os.path.join(root, "factor_control_settings.json"), "w") as f:
                json.dump({**self.factor_controls.config,
                           "lookup": self.factor_controls.lookup.to_dict("records"),
                           "timing": f"December 31 of outcome fiscal-year label minus {self.factor_controls.year_offset}; independent of report lag",
                           "missing_policy": "Resolve IID, backward-match nonmissing values, then equal-weight same-cutoff panel-company mean; include factor missingness indicators. No donors: leave missing.",
                           "imputation": "Automatic; means computed before window expansion and regression sample selection"}, f, indent=2)
            logger.info("Factor controls attached without changing panel row count; coverage:\n%s",
                        coverage.to_string(index=False))
        logger.info("Panel: %d rows, %d companies", len(panel), panel.companyid.nunique())

        # one regression per (family, outcome, window, lag) — separate models, never a shared RHS
        table = pd.DataFrame([r for fam in self.regressors for y_col in self.outcomes
                              for window in self.windows for lag in self.lags
                              for transform in self.outcome_transforms
                              for fe in self.fixed_effects_by_transform[transform]
                              for action_measure in measures_for_cell(window, lag)
                              for r in self._estimate(panel, y_col, fam, window, lag, fe, transform,
                                                      regression_mode="both", action_measure=action_measure)])
        if table.empty:
            raise ValueError("No estimable specifications; check sample coverage and control availability")
        dest = regression_results_csv(self.run_name)
        validate_action_samples(table).to_csv(
            os.path.join(os.path.dirname(dest), "action_measure_sample_audit.csv"), index=False)
        table.to_csv(dest, index=False)
        # the estimated count, not the grid product: thin cells are skipped and never appear
        planned = (len(self.regressors) * len(self.outcomes)
                   * sum(len(measures_for_cell(w, k)) for w in self.windows for k in self.lags)
                   * sum(len(v) for v in self.fixed_effects_by_transform.values()))
        estimated = table.groupby(SPEC_KEYS + ["regression_mode", "model_dummy"]).ngroups
        logger.info("Wrote %d coefficient rows over %d models from %d planned specification cells → %s",
                    len(table), estimated, planned, dest)
        self._write_spec_folders(table)
        for (mode, action_measure), block in table.groupby(["regression_mode", "action_measure"], sort=False):
            self._write_summary(block, mode, action_measure)
        with open(regression_summary_md(self.run_name), "w") as f:
            f.write("# Regression results\n\n"
                    "[Paper draft and combined results (PDF)](results/regression_results.pdf)\n\n"
                    "[Pooled: all family dummies jointly](summary_pooled.md)\n\n"
                    "[Separate: one dummy per model](summary_separate.md)\n\n"
                    "Both versions retain the same controls, fixed effects and winsorization. "
                    "Within a specification they use the same complete-case sample and cutoffs.\n")
            for action_measure, label in ACTION_MEASURES.items():
                if action_measure != "dummy":
                    f.write(f"\n## {label}\n\n"
                            f"[Pooled](summary_pooled_{action_measure}.md) · "
                            f"[Separate](summary_separate_{action_measure}.md)\n\n"
                            "Window 1, lags 0/1; coefficients per 10-percentage-point increase.\n")
        from carbontax.regression.plots import write_coefficient_plots
        graphs = write_coefficient_plots(
            table, os.path.join(regression_results_dir(self.run_name), "graphs"),
            controls=self.controls, fe_order=[fe_label(fe) for fe in self.fixed_effects],
            min_switchers=self.min_switchers,
            control_labels=(self.factor_controls.labels
                            if self.factor_controls else None))
        logger.info("Wrote %d coefficient plots", len(graphs))
        from carbontax.regression.paper_report import write_report
        write_report(self.run_name, self.report_section, table)
        return table

    def _add_sector(self, panel: pd.DataFrame) -> pd.DataFrame:
        """Map CIQ simple-industry descriptions to sector names on existing panels."""
        if not self.sector_mapping_csv:
            raise ValueError("sector FE requires regression.specs.sector_mapping_csv")
        if "simpleindustry" not in panel:
            raise KeyError("sector FE requires simpleindustry in the panel; rebuild the panel")
        mapping = pd.read_csv(self.sector_mapping_csv, dtype="string")
        keys = mapping["SIMPLEINDUSTRYDESCRIPTION"].str.strip()
        sectors = mapping["SECTORDESCRIPTION"].str.strip()
        if keys.isna().any() or keys.duplicated().any() or sectors.isna().any():
            raise ValueError("sector mapping must have unique, non-missing industries and sectors")
        panel = panel.copy()
        panel["sector"] = panel.simpleindustry.astype("string").str.strip().map(
            pd.Series(sectors.to_numpy(), index=keys))
        missing = panel.sector.isna()
        if missing.any():
            logger.warning("Sector mapping missing for %d panel rows; excluded only from sector FE "
                           "specifications. Industries: %s", missing.sum(),
                           panel.loc[missing, "simpleindustry"].unique().tolist())
        if any("sector_year" in fe for fe in self.fixed_effects):
            # Factorize pairs rather than concatenating labels, avoiding delimiter collisions.
            # Missing components stay missing so the specification's dropna excludes them.
            valid = panel[["sector", "year"]].notna().all(axis=1)
            panel["sector_year"] = pd.Series(pd.NA, index=panel.index, dtype="Int64")
            pairs = pd.MultiIndex.from_frame(panel.loc[valid, ["sector", "year"]])
            panel.loc[valid, "sector_year"] = pd.factorize(pairs)[0]
        return panel

    def _write_spec_folders(self, table: pd.DataFrame) -> None:
        """One subfolder per grid cell, with pooled and separate files side by side."""
        root = regression_tables_dir(self.run_name)
        os.makedirs(root, exist_ok=True)

        written = set()
        for (fam, y_col, window, lag, fe, transform, action_measure, mode), block in table.groupby(
                SPEC_KEYS + ["regression_mode"], sort=False):
            name = spec_name(fam, y_col, int(window), int(lag), fe.split("+") if fe != "none" else [], transform)
            folder = regression_spec_dir(self.run_name, name)
            if action_measure != "dummy":
                folder = os.path.join(folder, action_measure)
            os.makedirs(folder, exist_ok=True)
            block.to_csv(os.path.join(folder, f"results_{mode}.csv"), index=False)
            open(os.path.join(folder, f"summary_{mode}.md"), "w").write(
                self._mode_summary(fam, y_col, int(window), int(lag), fe, block, mode))
            written.add(os.path.relpath(folder, root))

        # a folder this run did not write is left over from an earlier config and would read as
        # current output. Named rather than deleted — these are results, not scratch files.
        stale = sorted(os.path.relpath(folder, root)
                       for folder, dirs, files in os.walk(root)
                       if "results.csv" in files and "summary.md" in files
                       and "_legacy" not in os.path.relpath(folder, root).split(os.sep)
                       and os.path.relpath(folder, root) not in written)
        if stale:
            logger.warning("%d spec folder(s) in %s are left over from an earlier config and were "
                           "NOT refreshed: %s", len(stale), root, ", ".join(stale))
        logger.info("Wrote %d spec folders → %s", len(written), root)

    def _mode_summary(self, fam, y_col, window, lag, fe, block, mode):
        if mode == "pooled":
            return self._spec_summary(fam, y_col, window, lag, fe, block)
        # Each coefficient has its own model, control estimate, R² and sample audit.
        measures = block[block.term == block.model_dummy]
        overview = measures[["term", "coef", "se", "p", "n_obs", "n_firms", "r2_within"]].copy()
        for col in ["coef", "se", "p", "r2_within"]:
            overview[col] = overview[col].map("{:.4f}".format)
        lines = [f"# {fam} · `{y_col}` · {block.iloc[0]['transform']} · window {window} "
                 f"· lag {lag} · fe {fe} · separate", "",
                 "One action variable per model, with the same controls, fixed effects, eligible sample "
                 "and winsorization cutoffs as the pooled specification. "
                 "Each row has its own R²; there is no joint R² for this collection.", "",
                 _md_table(overview), ""]
        for dummy, model in block.groupby("model_dummy", sort=False):
            lines += [f"## Model: `{dummy}`", "",
                      self._spec_summary(fam, y_col, window, lag, fe, model).replace("# ", "### ", 1), ""]
        return "\n".join(lines)

    def _spec_summary(self, fam: str, y_col: str, window: int, lag: int, fe: str,
                      block: pd.DataFrame) -> str:
        b = block.copy()
        b["stars"] = np.select([b.p < 0.01, b.p < 0.05, b.p < 0.10], ["***", "**", "*"], "")
        action_measure = block.iloc[0].get("action_measure", "dummy")
        flags = flags_for(fam, y_col, self.outcome_scope, action_measure, self.custom_regressors)
        mode = block.iloc[0].get("regression_mode", "pooled")
        if mode == "separate":
            flags = [block.iloc[0].model_dummy]
        # with no fixed effects pyfixest returns an Intercept row, which is neither
        b["kind"] = np.where(b.term.isin(flags), "flag", "control")

        show = pd.DataFrame({
            "term": b.term, "": b.kind.map({"flag": "", "control": "control"}),
            "coef": b.coef.map("{:+.4f}".format), "se": b.se.map("{:.4f}".format),
            "t": b.t.map("{:+.2f}".format), "p": b.p.map("{:.4f}".format), "sig": b.stars,
            "switchers": b.switchers.map(lambda v: "" if pd.isna(v) else f"{int(v)}"),
        }).sort_values(["", "p"])

        r = block.iloc[0]
        lhs = LHS_LABEL[r["transform"]]
        controls = f"{', '.join(self.controls)} + " if self.controls else ""
        fe_txt = " + ".join(f"{c} FE" for c in fe.split("+")) if fe != "none" else "no fixed effects"
        r2_txt = "Within-R²" if fe != "none" else "R²"
        return "\n".join([
            f"# {fam} · `{y_col}` · {r['transform']} · window {window} · lag {lag} · fe {fe} · {mode}", "",
            f"Action measure: {ACTION_MEASURES[action_measure]}. "
            + ("Dummy coefficients compare 0 to 1." if action_measure == "dummy" else
               "Share coefficients are per 10-percentage-point increase (share divided by 0.1)."), "",
            f"`{lhs} ~ {len(flags)} {fam} action variables + {controls}{fe_txt}`", "",
            f"- Sample: **{int(r.n_obs):,}** company-years over **{int(r.n_firms):,}** firms",
            f"- Standard errors: {SE_LABEL[bool(self.cluster)]} (`{r.vcov}`)",
            f"- Flags: {len(flags) - int(r.n_dropped_flags)} estimated, {int(r.n_dropped_flags)} "
            f"dropped, {int(r.n_collinear)} collinear"
            + (f" (`{r.collinear}`)" if isinstance(r.collinear, str) and r.collinear else ""),
            f"- {r2_txt}: {r.r2_within:.4f}", "",
            f"- Winsorization: {100 * self.winsor_tail:g}% in each tail; "
            f"{'transformed outcome only' if self.winsor_scope == 'outcome' else 'transformed outcome and continuous controls'}. "
            "Cutoffs use complete cases before fixed-effect singleton removal.", "",
            "`***` p<0.01, `**` p<0.05, `*` p<0.10. `switchers` = firms whose selected action variable changes over "
            "time; the min_switchers filter applies only with company fixed effects.", "",
            _md_table(show), "",
            f"Full precision and model identifiers in `results_{mode}.csv` beside this file.", "",
            "## Sample audit", "",
            *([r.sample_source, ""] if isinstance(r.sample_source, str) and r.sample_source else []),
            _md_table(pd.DataFrame(json.loads(r.sample_audit))), "",
            "Counts are sequential. Reports are aggregated into firm-years; wider windows can fill gap years. "
            "The panel retains all Trucost firm-years; report date matches do not gate outcomes. "
            "Zero-valued measures stay in; variable filtering does not remove non-switching firms.", "",
        ])

    def _estimate(self, panel: pd.DataFrame, y_col: str, fam: str, window: int, lag: int,
                  fe: list[str], transform: str | None = None,
                  regression_mode: str = "pooled", action_measure: str = "dummy") -> list[dict]:
        if regression_mode not in ("pooled", "separate", "both"):
            raise ValueError(f"Unknown regression mode: {regression_mode}")
        if transform is None:
            if len(self.outcome_transforms) != 1:
                raise ValueError("Specify transform when estimating a multi-transform run")
            transform = self.outcome_transforms[0]
        if transform not in TRANSFORMS:
            raise ValueError(f"Unknown outcome transform: {transform!r}")
        d = panel[panel.window == window].copy()
        audit = []
        def record(label, frame):
            audit.append({"Step": label, "Firm-years": f"{len(frame):,}",
                          "Companies": f"{frame.companyid.nunique():,}"})

        # Window 1 counts each retained filing once, unlike pooled report counts.
        base = panel[panel.window == 1]
        base = base[base.n_filings.notna()]
        sample_source = ""
        if not base.empty:
            sample_source = (f"{int(base.n_filings.sum()):,} retained reports aggregated into "
                             f"{len(base):,} firm-years across {base.companyid.nunique():,} companies "
                             "(window 1).")
        record(f"Panel (window {window})", d)
        controls = list(self.controls)
        report_controls = [c for c in controls if c in CONTROL_BUILDERS]
        factor_controls = [c for c in controls if c not in CONTROL_BUILDERS]
        for c in report_controls:
            d[c] = CONTROL_BUILDERS[c](d)
        if any(c not in d for c in factor_controls):
            raise KeyError("Factor controls are missing; attach annual factors before estimation")
        # Source lagged X from all report rows, independent of outcome eligibility.
        lag_source = d.copy()
        # Restrict outcome years only; preserve earlier reports for lag construction.
        if self.sample_start_year is not None:
            d = d[d.year >= self.sample_start_year]
        if self.sample_end_year is not None:
            d = d[d.year <= self.sample_end_year]
        if self.sample_start_year is not None or self.sample_end_year is not None:
            record("Configured outcome-year range", d)
        d = d[d[y_col].notna()]
        record("Current outcome available", d)
        if transform == "delta_log":
            prev = f"{y_col}_prev"
            if prev not in d.columns:
                raise KeyError(f"outcome_transform=delta_log needs {prev!r} in the panel; add "
                               f"{y_col!r} to regression.panel.previous_year_extra and rebuild")
            d = d[d[prev].notna()]
            record("Previous-year outcome available", d)
        if transform != "level":
            d = d[d[y_col] > 0]
            if transform == "delta_log":
                d = d[d[prev] > 0]
            record("Positive outcomes for logs", d)
        d["dep_y"] = (d[y_col].astype(float) if transform == "level" else np.log(d[y_col]))
        if transform == "delta_log":
            d["dep_y"] -= np.log(d[prev])

        # an outcome with no taxonomy scope (water, waste, the cross-scope aggregates) has no
        # matched or mismatched measure set, so those families simply do not apply to it
        scoped = fam in SCOPED_SETS or isinstance(self.custom_regressors.get(fam), dict)
        if scoped and y_col not in self.outcome_scope:
            logger.info("SKIP %s / %s / lag %d / fe %s: outcome has no scope in outcome_scope",
                        fam, y_col, lag, fe_label(fe))
            return []
        flags = flags_for(fam, y_col, self.outcome_scope, action_measure, self.custom_regressors)
        if not flags:  # an outcome-scoped family lists no measures for this outcome's scope
            logger.info("SKIP %s / %s: no measures for scope %s", fam, y_col, self.outcome_scope[y_col])
            return []
        missing = [f for f in flags if f not in d.columns]
        if missing:
            raise KeyError(f"{fam} flags absent from the panel: {missing}")
        # the controls move with the flags, not with y: log_n_chunks is the sampling exposure of
        # the report the flags were read from, so at lag k it has to be that year's chunk count.
        # A control describing the outcome instead (log_revenue) would want the opposite.
        if "report_measures_eligible" not in d:
            raise KeyError("Panel lacks report_measures_eligible; rebuild with carbontax-panel")
        # External factors already refer to the outcome year's prior December.
        # Only report-derived measures/controls move with the report lag.
        d = self._apply_lag(d, flags + report_controls + ["report_measures_eligible"],
                            lag, source=lag_source)
        d = d[d.report_measures_eligible.eq(True)]
        record(f"Report matching eligible at lag {lag}", d)
        d = d.dropna(subset=flags + report_controls)
        record(f"Measures and report controls available at lag {lag}", d)
        if factor_controls:
            d = d.dropna(subset=factor_controls)
            record("Prior-December financial controls available", d)
        # not for pyfixest, which drops NaN rows itself — this is so the switcher counts and the
        # zero-variance control check below are computed on the rows the regression actually uses
        d = d.dropna(subset=["dep_y"] + flags + controls + fe
                        + ([self.cluster] if self.cluster else []))
        record("Complete measures, controls and FE", d)
        complete_case_hash = sample_hash(d)
        if action_measure != "dummy":
            if not d[flags].ge(0).all(axis=None) or not d[flags].le(1).all(axis=None):
                raise ValueError("Action shares must lie in [0, 1]")
            # A one-unit RHS increase now means a 0.1 increase in the original share.
            d[flags] = d[flags].astype(float) / 0.1
        # A thin cell is a fact about the data, not a broken config, so it is skipped rather than
        # raised on: a grid is expected to have corners a sparse outcome cannot fill. Structural
        # problems above (absent columns, unknown config) still raise.
        # singleton firms are left to pyfixest (fixef_rm="singleton"), which removes them iteratively
        if len(d) < 50 or d.companyid.nunique() < self.minimum_firms:
            logger.warning("SKIP %s / %s / lag %d / fe %s: sample too small — %d rows, %d firms",
                           fam, y_col, lag, fe_label(fe), len(d), d.companyid.nunique())
            return []

        winsor_cols = ["dep_y"]
        if self.winsor_scope == "continuous":
            winsor_cols += [c for c in controls if c != "filed_this_year" and not c.endswith("__imputed")]
        d, winsor_audit = winsorize(d, winsor_cols, self.winsor_tail)

        # switcher counts are reported either way, but only gate the regressor set when the firm
        # FE is actually on: a dummy constant within firm is absorbed by that FE and contributes
        # nothing, whereas with no firm FE it still identifies off variation across firms.
        switchers = {f: count_switchers(d, f, "companyid") for f in flags}
        if "companyid" in fe:
            kept = [f for f in flags if switchers[f] >= self.min_switchers]
            reason = f"min_switchers={self.min_switchers}"
        else:
            kept = [f for f in flags if d[f].std() > 0]
            reason = "zero variance"
        if not kept:
            logger.warning("SKIP %s / %s / lag %d / fe %s: no flag survives %s",
                           fam, y_col, lag, fe_label(fe), reason)
            return []
        kept_controls = [c for c in controls if d[c].std() > 0]
        models = []
        if regression_mode in ("pooled", "both"):
            models.append(("pooled", "joint", kept))
        if regression_mode in ("separate", "both"):
            models.extend(("separate", flag, [flag]) for flag in kept)
        results = []
        for mode, dummy, model_flags in models:
            terms, diag = fe_ols(d, "dep_y", model_flags + kept_controls, fe, self.cluster)
            if diag['n_firms'] < self.minimum_firms:
                logger.warning("SKIP fitted model: %d firms after singleton removal, minimum %d",
                               diag['n_firms'], self.minimum_firms)
                continue
            model_audit = audit + [{"Step": "Final sample (after singleton removal)" if fe else "Final sample",
                                   "Firm-years": f"{diag['n_obs']:,}",
                                   "Companies": f"{diag['n_firms']:,}"}]
            results.extend([{"y": y_col, "transform": transform, "regressors": fam,
                 "action_measure": action_measure, "action_unit": 1.0 if action_measure == "dummy" else 0.1,
                 "complete_case_hash": complete_case_hash,
                 "regression_mode": mode, "model_dummy": dummy,
                 "window": window, "lag": lag,
                 "sample_source": sample_source,
                 "sample_audit": json.dumps(model_audit, ensure_ascii=False),
                 "winsorization_tail": self.winsor_tail,
                 "winsorization_scope": self.winsor_scope,
                 "winsorization_audit": json.dumps(winsor_audit),
                 "n_dropped_flags": len(flags) - len(kept) if mode == "pooled" else 0,
                 "n_family_filtered": len(flags) - len(kept),
                 **row, "switchers": switchers.get(row["term"], np.nan), **diag}
                for row in terms.to_dict("records")])
        logger.info("%s / %s / %s / w%d lag%d / %s / %s: fitted %d models",
                    fam, y_col, transform, window, lag, fe_label(fe), action_measure, len(models))
        return results

    @staticmethod
    def _apply_lag(d: pd.DataFrame, cols: list[str], lag: int,
                   source: pd.DataFrame | None = None) -> pd.DataFrame:
        """Pair y at year t with cols from year t-lag. Replaces cols, it does not add to them."""
        if lag == 0:
            return d
        # match on year explicitly rather than shifting rows: the panel has gaps, and a
        # positional shift would silently pair non-adjacent years
        past = (d if source is None else source)[CELL + cols].copy()
        past["year"] = past["year"] + lag
        return d.drop(columns=cols).merge(past, on=CELL, how="left", validate="one_to_one")

    def _write_summary(self, table: pd.DataFrame, mode: str = "pooled", action_measure="dummy") -> None:
        # an empty controls list is legal, so the term only appears when there is one
        controls = f"{', '.join(self.controls)} + " if self.controls else ""
        lhs = " / ".join(LHS_LABEL[t] for t in self.outcome_transforms)
        lines = [f"# Regression results — {mode} — {ACTION_MEASURES[action_measure]}", "",
                 "Dummy coefficients compare 0 to 1." if action_measure == "dummy" else
                 "Share coefficients represent a 10-percentage-point increase; window 1, lags 0/1.", "",
                 "All family action variables enter jointly." if mode == "pooled" else
                 "Each action variable is fitted separately with the same controls and fixed effects. "
                 "R² and other model diagnostics are reported per action variable in the individual summaries.", "",
                 f"`{lhs} ~ <action variables at t-lag> + {controls}<fixed effects>`. "
                 f"Standard errors {SE_LABEL[bool(self.cluster)]}. One regression per "
                 f"family × outcome × transformation × window × lag × fixed-effect set — the families are separate "
                 f"models, never a shared right-hand side, and a lag replaces the contemporaneous "
                 f"flags rather than joining them.", "",
                 f"Winsorization: {100 * self.winsor_tail:g}% per tail, scope `{self.winsor_scope}`. "
                 "Applied after transformation and complete-case selection, before FE singleton removal; "
                 "observations are capped, not trimmed. Per-variable cutoffs and counts are in "
                 "`winsorization_audit` in the results CSV.", "",
                 "Coefficient (standard error). `***` p<0.01, `**` p<0.05, `*` p<0.10."]

        # column order follows the config, so the specs read left to right the way they were asked for
        spec_order = [(t, w, k, fe_label(fe)) for t in self.outcome_transforms
                      for w in self.windows for k in self.lags
                      for fe in self.fixed_effects_by_transform[t]]

        # one table per (family, outcome), every window × lag side by side — the comparison to read
        for fam in self.regressors:
            for y_col in self.outcomes:
                block = table[(table.regressors == fam) & (table.y == y_col)
                              # flags only: a scoped family's set varies by outcome, so the
                              # controls are excluded by name rather than the flags by membership
                              # flags only: drop the controls by name and the no-FE intercept
                              & ~table.term.isin(self.controls + ["Intercept"])].copy()
                if block.empty:  # every spec for this pair was skipped as too thin
                    lines += ["", f"## {fam} — `{y_col}`", "", "_no spec produced an estimate._"]
                    continue
                block["stars"] = np.select(
                    [block.p < 0.01, block.p < 0.05, block.p < 0.10], ["***", "**", "*"], "")
                block["est"] = (block.coef.map("{:+.4f}".format) + block.stars
                                + " (" + block.se.map("{:.4f}".format) + ")")
                block["spec"] = (block["transform"] + " w" + block.window.astype(int).astype(str)
                                 + " lag" + block.lag.astype(int).astype(str)
                                 + " fe=" + block.fe)
                labels = [f"{t} w{w} lag{k} fe={e}" for t, w, k, e in spec_order]

                wide = block.pivot_table(index="term", columns="spec", values="est", aggfunc="first")
                wide = wide.reindex(columns=[c for c in labels if c in wide.columns])

                head = block.groupby("spec").first()
                lines += ["", f"## {fam} — `{y_col}`", ""]
                for lab in [c for c in labels if c in head.index]:
                    r = head.loc[lab]
                    if mode == "separate":
                        models = block[block.spec == lab]
                        lines.append(f"- {lab}: separate models; n={int(models.n_obs.min()):,}–"
                                     f"{int(models.n_obs.max()):,}; "
                                     f"{models.term.nunique()} action coefficients shown.")
                        continue
                    lines.append(f"- {lab}: n={int(r.n_obs):,} over {int(r.n_firms):,} firms, "
                                 f"{'R²' if r.fe == 'none' else 'within-R²'}={r.r2_within:.3f}, "
                                 f"{int(r.n_dropped_flags)} flags filtered, "
                                 f"{int(r.n_collinear)} dropped collinear")
                lines += ["", _markdown(wide)]

        lines += ["", f"Each specification’s `summary_{mode}.md` in `results/tables/` includes a sample audit "
                  "showing retained reports, usable firm-years, and companies at each restriction.", "",
                  f"Controls and full diagnostics are in `{regression_results_csv(self.run_name)}`."]
        suffix = "" if action_measure == "dummy" else "_" + action_measure
        dest = regression_summary_md(self.run_name).replace("summary.md", f"summary_{mode}{suffix}.md")
        open(dest, "w").write("\n".join(lines) + "\n")
        logger.info("Wrote summary → %s", dest)
