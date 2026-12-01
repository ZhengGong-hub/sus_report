"""PNG coefficient plots comparing fixed effects within an otherwise identical spec."""
from pathlib import Path
import textwrap

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
import numpy as np
import pandas as pd
from carbontax.regression.action_measures import ACTION_MEASURES, canonical_term

GROUP_KEYS = ["regressors", "y", "transform", "window", "lag", "regression_mode", "action_measure"]
FE_NAMES = {"none": "No fixed effects", "companyid+year": "Company + year FE",
            "sector+year": "Sector + year FE", "sector_year": "Sector × year FE",
            "companyid+sector_year": "Company + sector × year FE"}
COLORS = ["#194f78", "#d77920", "#25836d", "#9064a8", "#b84254", "#626262"]
MARKERS = ["o", "s", "D", "^", "v", "P"]


def term_label(term):
    term = canonical_term(term)
    if term.startswith(("tier1_", "measure_t1_")):  # scope buckets read as S1, S2, S3U, ...
        return term.removeprefix("tier1_").removeprefix("measure_t1_").removesuffix("_any").upper()
    for prefix in ("tier2_", "governance_", "measure_"):
        term = term.removeprefix(prefix)
    label = term.removesuffix("_any").replace("_", " ").capitalize()
    for old, new in {"Ppa": "PPA", "Rec goo": "RECs / guarantees of origin", "Nbs": "Nature-based solutions",
                     "Tech cdr": "Technological carbon removal", "Fgas": "F-gas", " eol": " end of life"}.items():
        label = label.replace(old, new)
    return label


def write_coefficient_plots(table, directory, *, controls, fe_order, min_switchers, control_labels=None):
    """Overlay estimator-provided 90% and 95% pointwise confidence intervals."""
    directory = Path(directory)
    if "action_measure" not in table:
        table = table.assign(action_measure="dummy")
    directory.mkdir(parents=True, exist_ok=True)
    required = {"ci_low", "ci_high", "ci90_low", "ci90_high", *GROUP_KEYS, "fe", "term", "coef"}
    if required - set(table):
        raise ValueError("Plotting requires fresh regression results with confidence intervals")
    paths = []
    for (family, outcome, transform, window, lag, mode, action_measure), block in table.groupby(GROUP_KEYS, sort=False):
        # Measures are the focus; controls are named in the caption and remain in the model.
        measures = block[~block.term.isin(list(controls) + ["Intercept"])].copy()
        if measures.empty:
            continue
        effects = [e for e in fe_order if e in set(block.fe)]
        effects += [e for e in block.fe.unique() if e not in effects]
        # One shared ordering for all models, analogous to the reference's sorted rows.
        terms = measures.groupby("term", sort=False).coef.mean().sort_values().index.tolist()
        control_labels = control_labels or {}
        control_text = textwrap.fill("Controls (included, not plotted): " +
                                     (", ".join(control_labels.get(c, c) for c in controls) or "none"),
                                     width=135)
        extra_header = .24 * control_text.count("\n")
        height = max(6.8, 3.8 + .36 * len(terms) + .22 * len(effects)) + extra_header
        fig, ax = plt.subplots(figsize=(12.5, height))
        fig.subplots_adjust(left=.36, right=.97, top=1-(2.25+extra_header)/height, bottom=1.45/height)
        fig.suptitle(f"Reported carbon measures — {mode} — {ACTION_MEASURES[action_measure]}", x=.03, ha="left", y=1-.18/height,
                     fontsize=16, fontweight="bold")
        lhs = {"log": "ln(Y)", "delta_log": "ln(Y[t]) − ln(Y[t−1])", "level": "Y"}[transform]
        if "winsorization_tail" in block:
            setting = block.iloc[0]
            lhs += (f"; winsor {100 * setting.winsorization_tail:g}% each tail"
                    f" ({setting.winsorization_scope})")
        caption = (f"Outcome: {outcome}\n"
                   f"Y transform: {lhs}  |  Regressors: {family}  |  Window: {window} year(s)  |  Lag: {lag} year(s)\n"
                   f"{control_text}\n"
                   f"Standard errors: {', '.join('HC1 (heteroskedasticity-robust)' if v == 'HC1' else v.replace('CRV1:', 'Clustered by ') for v in block.vcov.unique())}  |  Intervals: 90% and 95% (pointwise)")
        fig.text(.03, 1-.55/height, caption, ha="left", va="top", fontsize=10, linespacing=1.6)
        fig.legend(handles=[
            Line2D([0], [0], color="#555555", lw=1.3, alpha=.55, label="95% CI — thin outer line"),
            Line2D([0], [0], color="#555555", lw=3.5, label="90% CI — thick inner line"),
            Line2D([0], [0], color="#555555", marker="o", linestyle="None", markersize=5,
                   label="Coefficient estimate")],
            loc="upper left", bbox_to_anchor=(.03, 1-(1.65+extra_header)/height), ncol=3,
            frameon=False, fontsize=9, borderaxespad=0)
        offsets = np.linspace(-.27, .27, len(effects)) if len(effects)>1 else [0]
        for i, (fe, offset) in enumerate(zip(effects, offsets)):
            rows = measures[measures.fe == fe].set_index("term").reindex(terms)
            valid = rows[["coef", "ci_low", "ci_high", "ci90_low", "ci90_high"]].notna().all(axis=1)
            rows = rows[valid]
            meta = block[block.fe == fe].iloc[0]
            label = (f"{FE_NAMES.get(fe, fe)}  ·  N={int(meta.n_obs):,}, firms={int(meta.n_firms):,}"
                     f"  ·  {int(meta.n_dropped_flags)} filtered, {int(meta.n_collinear)} collinear")
            if mode == "separate":
                models = block[block.fe == fe].drop_duplicates("model_dummy")
                def span(col):
                    lo, hi = int(models[col].min()), int(models[col].max())
                    return f"{lo:,}" if lo == hi else f"{lo:,}–{hi:,}"
                label = (f"{FE_NAMES.get(fe, fe)} · N={span('n_obs')}, firms={span('n_firms')}"
                         f" · {len(models)} separate models")
            ax.errorbar(rows.coef, np.flatnonzero(valid)+offset,
                        xerr=np.vstack([rows.coef-rows.ci_low, rows.ci_high-rows.coef]),
                        fmt="none", color=COLORS[i % len(COLORS)],
                        alpha=.55, elinewidth=1.3, capsize=2, zorder=2)
            ax.errorbar(rows.coef, np.flatnonzero(valid)+offset,
                        xerr=np.vstack([rows.coef-rows.ci90_low, rows.ci90_high-rows.coef]),
                        fmt=MARKERS[i % len(MARKERS)], color=COLORS[i % len(COLORS)],
                        markersize=5, elinewidth=3.5, capsize=0, label=label, zorder=3)
        ax.axvline(0, color="#c33954", lw=1.1, zorder=0)
        ax.set_yticks(range(len(terms)), [textwrap.fill(term_label(t), 37) for t in terms], fontsize=10)
        ax.set_ylim(len(terms)-.4, -.6)
        ax.set_axisbelow(True)
        ax.grid(axis="y", color="#e4edf1", linewidth=.9)
        ax.spines[["top", "right"]].set_visible(False)
        ax.spines[["left", "bottom"]].set_color("#888888")
        units = "log points" if transform != "level" else "outcome units"
        change = "0 to 1" if action_measure == "dummy" else "10-percentage-point share increase"
        ax.set_xlabel(f"Estimated coefficient ({units}; {change})", fontsize=10)
        ax.legend(loc="lower left", bbox_to_anchor=(0, 1.02), fontsize=9, frameon=False, borderaxespad=0)
        fig.text(.03, .16/height,
                 ("All measure coefficients are estimated jointly within each model. " if mode == "pooled" else
                  "Each measure is estimated in its own regression with the same controls and fixed effects. ")
                 + "Zero-valued measures remain in the sample.\n"
                 f"Missing dots indicate filtered/absorbed terms. Company FE uses min_switchers={min_switchers}; "
                 "other FE uses a variance check.\nSamples can differ across FE models. Rows ordered by mean coefficient across the models shown.",
                 fontsize=9, color="#555555", va="bottom", linespacing=1.5)
        folder = directory / outcome / transform / family
        if action_measure != "dummy":
            folder = folder / action_measure
        folder.mkdir(parents=True, exist_ok=True)
        path = folder / f"w{window}__lag{lag}_{mode}.png"
        fig.savefig(path, dpi=180, facecolor="white")
        plt.close(fig)
        paths.append(path)
    return paths
