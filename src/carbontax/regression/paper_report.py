"""Build the editable LaTeX draft from saved estimates, without re-estimation."""
from __future__ import annotations

import hashlib
from datetime import datetime
from zoneinfo import ZoneInfo
import json
import logging
from pathlib import Path
import shutil
import subprocess
import textwrap

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.ticker import MaxNLocator
import numpy as np
import pandas as pd

from carbontax.config import load_run_config
from carbontax.paths import regression_results_csv, regression_results_dir
from carbontax.regression.plots import FE_NAMES, term_label
from carbontax.regression.regressor import flags_for
from carbontax.regression.action_measures import ACTION_MEASURES, canonical_term

logger = logging.getLogger(__name__)
OUTCOMES = {
    "intensity_ghg_scope_1": "Scope 1 emissions intensity",
    "intensity_ghg_scope_2_location_based": "Scope 2 intensity (location-based)",
    "intensity_ghg_scope_2_market_based": "Scope 2 intensity (market-based)",
    "intensity_ghg_scope_3_downstream_total": "Scope 3 downstream intensity",
    "intensity_ghg_direct_and_first_tier_indirect": "Direct and first-tier indirect intensity",
    "impact_ratio_ghg_direct_and_indirect_cost": "Direct and indirect GHG cost impact ratio",
}
TRANSFORMS = {"log": "Log level", "delta_log": "Change in log", "level": "Level"}
FAMILIES = {"tier1": "Tier 1", "tier2": "Tier 2", "scope_matched": "Scope-matched"}
MODES = {"pooled": ("#2166ac", "o", -.16), "separate": ("#b2182b", "s", .16)}
REPORT_ACTION_MEASURES = ("dummy",)  # Presentation only; saved share estimates are retained.


def tex(value):
    mapping = {"\\": r"\textbackslash{}", "&": r"\&", "%": r"\%", "$": r"\$",
               "#": r"\#", "_": r"\_", "{": r"\{", "}": r"\}",
               "~": r"\textasciitilde{}", "^": r"\textasciicircum{}", "×": r"$\times$"}
    return "".join(mapping.get(c, c) for c in str(value))


def select_results(table, extra_families=()):
    # extra_families: experiment-defined regressor families, reported beside the built-in ones
    families = list(FAMILIES) + list(extra_families)
    selected = table[table.window.eq(1) & table.lag.eq(1) & table['transform'].isin(['log', 'delta_log']) &
                     table.regressors.isin(families)].copy()
    if selected.empty:
        raise ValueError("No window-1, lag-1 log/delta-log report specifications in saved results")
    if "action_measure" not in selected:
        selected["action_measure"] = "dummy"
    selected = selected[selected.action_measure.isin(REPORT_ACTION_MEASURES)].copy()
    if selected.empty:
        raise ValueError("No dummy results available for the current PDF selection")
    keys = ["y", "transform", "regressors", "fe", "lag", "action_measure", "regression_mode", "model_dummy", "term"]
    if selected.duplicated(keys).any():
        raise ValueError("Duplicate report coefficient keys")
    if selected.groupby(['y', 'regressors', 'action_measure', 'transform']).fe.nunique().gt(1).any():
        raise ValueError("Paired transformation report requires one FE specification per transformation")
    return selected


def measure_rows(block):
    # measure_ = experiment-defined measures (carbontax.experiments)
    return block[block.term.str.startswith(("tier1_", "tier2_", "measure_")) &
                 (block.regression_mode.eq("pooled") | block.term.eq(block.model_dummy))]


def mode_rows(block, mode):
    return measure_rows(block[block.regression_mode.eq(mode)]).set_index("term")


def interval_limits(group):
    intervals = measure_rows(group)[["ci_low", "ci_high"]].to_numpy().ravel()
    intervals = intervals[np.isfinite(intervals)]
    lo, hi = (min(0., intervals.min()), max(0., intervals.max())) if len(intervals) else (-1., 1.)
    pad = .07 * (hi-lo) if hi > lo else .1
    return lo-pad, hi+pad


def canonical_rows(group):
    group = group.copy()
    group["term"] = group.term.map(canonical_term)
    group["model_dummy"] = group.model_dummy.map(canonical_term)
    return group


def paired_figure(group, terms, limits=None):
    """Lag-1 log level/change panels, with shared labels and untruncated CI limits."""
    # Leave vertical room for outcome/setup headings while preserving chart width.
    height = max(2.8, .18 * len(terms) + 1.05)
    # Widen both panels without expanding the space reserved for row labels.
    width = 8.5
    left = 2.38 / width
    plot_center = (left + .99) / 2
    fig, axes = plt.subplots(1, 2, figsize=(width, height), sharex=True, sharey=True)
    fig.subplots_adjust(left=left, right=.99, wspace=.12, bottom=.50/height, top=1-1.0/height)
    limits = interval_limits(group) if limits is None else limits
    for panel_index, (transform, ax) in enumerate(zip(('log', 'delta_log'), axes)):
        block = group[group['transform'].eq(transform) & group.lag.eq(1)]
        for mode, (color, marker, offset) in MODES.items():
            rows = mode_rows(block, mode).reindex(terms)
            valid = rows[["coef", "ci_low", "ci_high", "ci90_low", "ci90_high"]].notna().all(axis=1)
            rows = rows[valid]
            y = np.flatnonzero(valid) + offset
            for low, high, width, alpha in [("ci_low", "ci_high", .8, .5),
                                            ("ci90_low", "ci90_high", 2.0, 1.)]:
                ax.errorbar(rows.coef, y, xerr=np.vstack([rows.coef-rows[low], rows[high]-rows.coef]),
                            fmt="none", color=color, alpha=alpha, elinewidth=width, capsize=0)
            ax.plot(rows.coef, y, marker, color=color, markersize=3, linestyle="none")
        ax.axvline(0, color="#666666", lw=.7)
        ax.set_xlim(*limits)
        ax.xaxis.set_major_locator(MaxNLocator(nbins=3))
        ax.set_ylim(len(terms)-.45, -.6)
        present = set(measure_rows(block).term)
        for i, term in enumerate(terms):
            if term not in present:
                ax.text(.02, i, "not estimated", transform=ax.get_yaxis_transform(),
                        color="#777777", fontsize=6.5, va="center")
        ax.grid(axis="y", color="#e9edf0", lw=.6)
        ax.set_axisbelow(True)
        ax.spines[["top", "right"]].set_visible(False)
        ax.tick_params(axis="x", labelsize=8)
        models = block.drop_duplicates(["regression_mode", "model_dummy"])
        if models.empty:
            sample = "No model available"
        elif len(models[["n_obs", "n_firms"]].drop_duplicates()) == 1:
            m = models.iloc[0]
            sample = f"Both: N={int(m.n_obs):,}; firms={int(m.n_firms):,}"
        else:
            notes = []
            for mode, b in models.groupby("regression_mode", sort=False):
                def span(col):
                    a, z = int(b[col].min()), int(b[col].max())
                    return f"{a:,}" if a == z else f"{a:,}-{z:,}"
                notes.append(f"{mode.capitalize()}: N={span('n_obs')}; firms={span('n_firms')}")
            sample = "\n".join(notes)
        fe_text = '; '.join(FE_NAMES.get(fe, fe) for fe in block.fe.unique())
        ax.set_title(f"({'ab'[panel_index]}) {TRANSFORMS[transform]} | Lag 1\n{fe_text}\n{sample}", fontsize=7.5, pad=8)
    axes[0].set_yticks(range(len(terms)), [textwrap.fill(term_label(t), 34) for t in terms], fontsize=8)
    axes[1].tick_params(axis="y", labelleft=False, left=False)
    units = "log points" if group.iloc[0]["transform"] != "level" else "outcome units"
    change = "0 to 1" if group.iloc[0].get("action_measure", "dummy") == "dummy" else "per 10 pp share increase"
    fig.supxlabel(f"Coefficient ({units}; {change})", fontsize=8, x=plot_center, y=.03/height)
    handles = [Line2D([], [], color=c, marker=m, lw=1.5, markersize=3, label=mode.capitalize())
               for mode, (c, m, _) in MODES.items()]
    handles += [Line2D([], [], color="#555555", lw=.8, alpha=.5, label="95% CI"),
                Line2D([], [], color="#555555", lw=2, label="90% CI")]
    fig.legend(handles=handles, loc="upper center", bbox_to_anchor=(plot_center, 1-.02/height),
               ncol=4, frameon=False, fontsize=8)
    return fig


def num(value):
    return "--" if pd.isna(value) else f"{value:.4f}"


def estimate(row):
    if row is None: return "--"
    stars = "***" if row.p < .01 else "**" if row.p < .05 else "*" if row.p < .1 else ""
    return f"{row.coef:.4f}{stars} ({row.se:.4f})"


def table_tex(block, terms):
    pooled, separate = mode_rows(block, "pooled"), mode_rows(block, "separate")
    lines = [r"{\footnotesize\setlength{\tabcolsep}{3pt}",
             r"\begin{longtable}{@{}p{.28\linewidth}rrrrr@{}}", r"\toprule",
             r"Measure & Pooled (SE) & $p$ & Separate (SE) & $p$ & Sep. $R^2_w$ \\",
             r"\midrule\endfirsthead", r"\toprule",
             r"Measure & Pooled (SE) & $p$ & Separate (SE) & $p$ & Sep. $R^2_w$ \\",
             r"\midrule\endhead", r"\bottomrule\endfoot"]
    for term in terms:
        p = pooled.loc[term] if term in pooled.index else None
        s = separate.loc[term] if term in separate.index else None
        lines.append(" & ".join([tex(term_label(term)), estimate(p), num(p.p) if p is not None else "--",
                                 estimate(s), num(s.p) if s is not None else "--",
                                 num(s.r2_within) if s is not None else "--"]) + r" \\")
    lines += [r"\end{longtable}}", r"{\footnotesize Standard errors in parentheses. "
              r"*** $p<0.01$, ** $p<0.05$, * $p<0.10$. -- indicates no estimated coefficient "
              r"(filtered/absorbed term). $R^2_w$ is within-$R^2$ for each separate model; "
              r"it is not shared across measures. Control coefficients are in the full CSV tables.}"]
    return "\n".join(lines)


def model_note(block):
    notes = []
    for mode in MODES:
        models = block[block.regression_mode.eq(mode)].drop_duplicates("model_dummy")
        if models.empty:
            notes.append(f"{mode.capitalize()}: no model available.")
            continue
        def span(col):
            lo, hi = int(models[col].min()), int(models[col].max())
            return f"{lo:,}" if lo == hi else f"{lo:,}--{hi:,}"
        note = f"{mode.capitalize()}: N={span('n_obs')}; firms={span('n_firms')}."
        if mode == "pooled":
            note += rf" Within-$R^2$={models.iloc[0].r2_within:.4f}."
        else:
            note += f" {len(models)} individual models."
        notes.append(note)
    return " ".join(notes)


def write_report(run_name, section, table=None):
    generated_at = datetime.now(ZoneInfo("Europe/Zurich"))
    timestamp = generated_at.strftime("%Y-%m-%d %H:%M %Z")
    root = Path.cwd()
    source = Path(regression_results_csv(run_name))
    output = Path(regression_results_dir(run_name)).resolve()
    output.mkdir(parents=True, exist_ok=True)
    table = pd.read_csv(source) if table is None else table
    selected = select_results(table, section.get("custom_regressors", {}))
    factors_path = source.parent / "factor_control_settings.json"
    factor_names = []
    data_notes = [r"\subsection{Financial controls and missing values}"]
    methods = [r"\subsection{Outcomes and regression specifications}",
               "Panel years are Trucost fiscal-year labels. Only one-year report windows are included "
               "here, with prior-year measures only (lag 1). The left panel shows log level; "
               "the right shows change in log. Each panel retains its own fixed effects and sample. "
               "The underlying regression grid may additionally include wider windows.",
               r"Log levels use $\ln(Y_{it})$; log changes use $\ln(Y_{it})-\ln(Y_{i,t-1})$. "
               "Pooled models include all retained measures in a family jointly. Separate models "
               "include one measure at a time with the same controls and fixed effects."]
    if set(selected.action_measure) == {"dummy"}:
        methods.append("This report presents dummy specifications only. Coefficients compare an "
                       "action indicator of one with zero. Continuous share specifications remain "
                       "saved separately but are omitted from this report.")
    if selected.action_measure.ne("dummy").any():
        methods.append(
            "Each outcome/analysis has three consecutive figures: dummy, share of "
            "total chunks, and share of filtered chunks. The numerator is the number of chunks "
            "flagged for that action (not the number of individual mentions). Denominators are "
            "all report chunks and retained keyword-filtered chunks, respectively, summed over "
            "reports before division. Observed zeros are retained; missing reports are not coded zero. "
            "Shares enter as share/0.1, so coefficients and intervals represent a 10-percentage-point "
            "increase. Dummy coefficients represent a change from zero to one. Their magnitudes "
            "are not directly comparable. The two share figures share x-axis limits; dummy figures "
            "have their own scale. Row order is fixed across all three versions using log-level dummy estimates "
            "where available. Exact observation identities and outcome winsorization cutoffs are "
            "checked across estimable versions and modes by the regression runner.")
    methods.append(r"\subsection{Fixed effects, inference and sample restrictions}")
    for transform, b in selected.groupby("transform", sort=False):
        methods.append(tex(TRANSFORMS.get(transform, transform)+": "+
                           "; ".join(FE_NAMES.get(fe, fe) for fe in b.fe.unique())) + ".")
    methods.append("Standard errors: " + tex(
        "; ".join(v.replace("CRV1:", "firm-clustered CRV1: ") for v in selected.vcov.unique())) + ".")
    for tail, scope in selected[["winsorization_tail", "winsorization_scope"]].drop_duplicates().itertuples(index=False, name=None):
        methods.append(tex(f"Winsorization: {100*tail:g}% in each tail; scope: {scope}. ") +
                       "Cutoffs use complete cases before fixed-effect singleton removal.")
    methods.append("Report-derived controls: " + tex(", ".join(section["controls"]) or "none") + ". "
                   "These move with the report lag. Zero-valued observed measures remain in the sample.")
    if table.term.str.startswith("control_").any():
        if not factors_path.exists():
            raise FileNotFoundError("Financial-control metadata missing; rebuild regressions before reporting")
        factors = json.loads(factors_path.read_text())
        factor_names = factors["names"]
        data_notes += ["Financial-control timing: " + tex(factors["timing"]) + ". " +
                    tex(f"Backward matching tolerance: {factors['tolerance_days']} days. ") +
                    tex(factors["missing_policy"]),
                    "Financial controls: " + tex("; ".join(factor_names)) + ". "
                    "Source ASOFDATE is not necessarily the original publication date; revision-related "
                    "look-ahead is not ruled out by this matching rule."]
        methods.append("The financial controls and missing-value treatment are described in the "
                       "data section. Their timing is anchored to the outcome year, independently "
                       "of the report-measure lag.")
    else:
        data_notes.append("No financial-control coefficients are present in the saved estimates.")
    methods += [tex(f"Company-FE models retain measures with at least {section['min_switchers']} switching firms; ")+
                "a switching firm has a change in the selected action variable. Models without company FE "
                "use a variance check. Collinear terms can be absorbed."]
    reading_guide = ("Blue circles show pooled estimates; red squares show separate estimates. Thin lines "
                r"show 95\% intervals, thick lines 90\% intervals. These are pointwise, not simultaneous "
                "intervals. Log level and change in log share row labels and x-axis limits in paired panels. "
                "They are different dependent variables; their coefficients do not have identical interpretations. "
                "A missing point is not a zero estimate. Rows without either series are marked "
                "not estimated. The charts are descriptive evidence, not causal claims. "
                "Full coefficient tables remain available in the separate CSV and Markdown outputs.")
    (output / "paper_data.tex").write_text("\n\n".join(data_notes))
    (output / "paper_methods.tex").write_text("\n\n".join(methods))
    figures = output / "paper_figures"
    figures.mkdir(exist_ok=True)
    lines = [r"\section{Regression results}", "All figures below use a one-year report window and lag 1. "
             "Panel (a) shows log level and panel (b) shows change in log. "
             "Outcomes without a single assigned scope have no scope-matched specification.",
             r"\subsection*{Reading the regression figures}", reading_guide, r"\clearpage"]
    manifest = {"source": str(source), "sha256": hashlib.sha256(source.read_bytes()).hexdigest(),
                "generated_at": generated_at.isoformat(timespec="seconds"),
                "generation_timezone": "Europe/Zurich", "watermark": timestamp,
                "window": 1, "lags": [1], "action_measures": list(REPORT_ACTION_MEASURES),
                "panel_transforms": ["log", "delta_log"], "figures": [], "specifications": []}
    for outcome_index, (outcome, outcome_rows) in enumerate(selected.groupby("y", sort=False)):
        if outcome_index:
            lines.append(r"\clearpage")
        lines.append(r"\subsection{"+tex(OUTCOMES.get(outcome, outcome))+"}")
        for group_index, (family, group) in enumerate(outcome_rows.groupby("regressors", sort=False)):
            if group_index:
                lines.append(r"\clearpage")
            group = canonical_rows(group)
            # Do not average dummy and share coefficients, which have different units.
            estimated = measure_rows(group[group.action_measure.eq("dummy") & group['transform'].eq('log')]).groupby("term").coef.mean().sort_values().index.tolist()
            expected = flags_for(family, outcome, section["outcome_scope"], custom_regressors=section.get("custom_regressors"))
            terms = estimated + [t for t in expected if t not in estimated]
            heading = f"{OUTCOMES.get(outcome,outcome)} / {FAMILIES.get(family, family)} / Lag 1"
            share_limits = interval_limits(group[group.action_measure.ne("dummy")])
            available = [a for a in ACTION_MEASURES if group.action_measure.eq(a).any()]
            for action_index, action_measure in enumerate(available):
                if action_index:
                    lines.append(r"\clearpage")
                variant = group[group.action_measure.eq(action_measure)]
                lines.append(r"\subsubsection{"+tex(FAMILIES.get(family, family)+" / Lag 1 / "+ACTION_MEASURES[action_measure])+"}")
                lines += [r"\begin{figure}[H]\centering\singlespacing",
                          r"\caption{"+tex(heading+" / "+ACTION_MEASURES[action_measure])+"}",
                          r"\label{fig:results-"+str(len(manifest['figures'])+1)+"}",
                          r"\caption*{\small Panel (a): log level. Panel (b): change in log. "
                          r"Blue circles: pooled; red squares: separate. Thin lines: 95\% CI; thick lines: 90\% CI.}"]
                name = f"{outcome}__{family}__lag1__log-and-delta-log__{action_measure}.pdf"
                fig = paired_figure(variant, terms,
                                    limits=None if action_measure == "dummy" else share_limits)
                fig.savefig(figures/name, format="pdf")
                plt.close(fig)
                manifest["figures"].append(name)
                for (transform, fe), block in variant.groupby(["transform", "fe"], sort=False):
                    manifest["specifications"].append(dict(y=outcome, transform=transform, regressors=family,
                                                           fe=fe, lag=1, action_measure=action_measure))
                # Use nearly the full portrait page width, retaining safe side margins.
                lines += [r"\makebox[\linewidth][c]{\includegraphics[width=1.18\linewidth,height=.68\textheight,keepaspectratio]{\ResultsRoot/paper_figures/"+name+r"}}"]
                fit_notes = []
                for transform in ('log', 'delta_log'):
                    block = variant[variant['transform'].eq(transform)]
                    pooled = block[block.regression_mode.eq("pooled")]
                    separate = block[block.regression_mode.eq("separate")].model_dummy.nunique()
                    fit_notes.append(f"{TRANSFORMS[transform]}: " +
                                     (rf"pooled within-$R^2$={pooled.iloc[0].r2_within:.4f}; " if not pooled.empty else "")+
                                     f"{separate} separate models.")
                lines += [r"\figtext{"+" ".join(fit_notes)+"}"]
                change = "dummy" if action_measure == "dummy" else "share"
                lines += [r"\fignote{Missing points indicate filtered or absorbed terms, not zero effects. "
                              + (tex(f"Company-FE models require at least {section['min_switchers']} firms "
                                     f"whose {change} changes within the estimation sample. ")
                                 if variant.fe.str.contains('companyid', regex=False).any() else "Constant or collinear terms can be excluded. ")
                              + r"Intervals are pointwise; full estimates are in the separate tables.}",
                          r"\end{figure}"]
    (output/"paper_results.tex").write_text("\n\n".join(lines))
    (output/"paper_manifest.json").write_text(json.dumps(manifest, indent=2))
    engine = shutil.which("pdflatex")
    if not engine:
        raise RuntimeError("pdflatex is required to compile the paper; generated LaTeX is available in results/")
    build = output/"paper_build"
    build.mkdir(exist_ok=True)
    relative = output.relative_to(root).as_posix()
    command = [engine, "-interaction=nonstopmode", "-halt-on-error", "-no-shell-escape",
               f"-output-directory={build}", "-jobname=regression_results",
               r"\def\ReportGeneratedAt{"+timestamp+r"}\def\ResultsRoot{"+relative+r"}\input{paper/main.tex}"]
    for _ in range(3):
        completed = subprocess.run(command, cwd=root, capture_output=True, text=True)
        (build/"compile_output.txt").write_text(completed.stdout+completed.stderr)
        if completed.returncode:
            raise RuntimeError(f"LaTeX compilation failed; see {build/'compile_output.txt'}\n"+completed.stdout[-2000:])
    final = output/"regression_results.pdf"
    shutil.copy2(build/"regression_results.pdf", final)
    logger.info("Paper: %d combined figures -> %s", len(manifest["figures"]), final)
    return final


def main():
    from carbontax.regression.run_regressions import CONFIG_PATH
    cfg = load_run_config(CONFIG_PATH)
    print(write_report(cfg["run_name"], cfg["regression"]["specs"]))


if __name__ == "__main__":
    main()
