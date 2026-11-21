import unittest
from unittest.mock import patch

import numpy as np
import pandas as pd

from carbontax.config import load_run_config
from carbontax.regression.action_measures import action_terms, canonical_term, measures_for_cell
from carbontax.regression.estimator import fe_ols, sample_hash
from carbontax.regression.regressor import Regressor, flags_for, validate_action_samples
from carbontax.regression.paper_report import select_results, canonical_rows, paired_figure
import matplotlib.pyplot as plt


class ActionMeasuresTest(unittest.TestCase):
    def setUp(self):
        self.reg = Regressor("test", load_run_config("config/run_test_trucost.yaml")["regression"]["specs"])
        self.reg.controls = ["log_n_chunks"]
        rng = np.random.default_rng(91)
        self.frame = pd.DataFrame({
            "companyid": np.repeat(np.arange(40), 4),
            "year": np.tile(np.arange(2010, 2014), 40), "window": 1,
            "n_filings": 1, "n_chunks": rng.integers(10, 30, 160),
            "outcome": np.exp(rng.normal(size=160)), "report_measures_eligible": True,
        })
        for flag in flags_for("tier1", "outcome", {}):
            self.frame[flag] = 1
            self.frame[flag.removesuffix("_any") + "_share_total_chunk"] = rng.uniform(.01, .3, 160)
            self.frame[flag.removesuffix("_any") + "_share_filtered_chunk"] = rng.uniform(.3, .9, 160)

    def test_mapping_and_grid(self):
        dummy = flags_for("tier1", "outcome", {})
        shares = flags_for("tier1", "outcome", {}, "share_total_chunk")
        self.assertEqual([canonical_term(t) for t in shares], dummy)
        self.assertEqual(len(measures_for_cell(1, 1)), 3)
        self.assertEqual(measures_for_cell(3, 1), ["dummy"])
        scope = {"y": "S1"}
        self.assertEqual(flags_for("scope_matched", "y", scope, "share_filtered_chunk"),
                         action_terms(flags_for("scope_matched", "y", scope), "share_filtered_chunk"))
        with self.assertRaises(ValueError):
            action_terms(dummy, "unknown")

    def test_share_lag_scaling_and_own_variation_filter(self):
        calls = []
        def estimator(d, y, rhs, fe, cluster):
            calls.append((d.copy(), rhs))
            return pd.DataFrame({"term": rhs, "coef": .1}), {
                "n_obs": len(d), "n_firms": d.companyid.nunique(), "fe": "+".join(fe)}
        with patch("carbontax.regression.regressor.fe_ols", side_effect=estimator):
            dummy = self.reg._estimate(self.frame, "outcome", "tier1", 1, 1,
                                       ["companyid", "year"], "log", "both")
            share = self.reg._estimate(self.frame, "outcome", "tier1", 1, 1,
                                       ["companyid", "year"], "log", "both", "share_total_chunk")
        self.assertEqual(dummy, [])  # Present in every year, so no dummy switchers.
        self.assertEqual(len(calls), 6)  # Shares change within all 40 firms.
        flags = flags_for("tier1", "outcome", {}, "share_total_chunk")
        sample, rhs = calls[0]
        self.assertEqual(rhs, flags + ["log_n_chunks"])
        expected = self.frame[self.frame.year < 2013].copy()
        expected["year"] += 1
        aligned = sample.merge(expected, on=["companyid", "year"], suffixes=("", "_source"))
        for f in flags:
            np.testing.assert_allclose(aligned[f], aligned[f + "_source"] / .1)
        np.testing.assert_allclose(aligned.log_n_chunks, np.log(aligned.n_chunks_source))
        for (d, rhs), f in zip(calls[1:], flags):
            pd.testing.assert_frame_equal(d, sample)
            self.assertEqual(rhs, [f, "log_n_chunks"])
        self.assertTrue(all(r["action_unit"] == .1 for r in share))

    def test_real_fit_scaling_and_sample_identity(self):
        frame = self.frame.copy()
        frame["x"] = frame[flags_for("tier1", "outcome", {}, "share_total_chunk")[0]]
        frame["y"] = np.log(frame.outcome)
        raw, d0 = fe_ols(frame, "y", ["x"], ["companyid", "year"], "companyid")
        frame["x"] /= .1
        scaled, d1 = fe_ols(frame, "y", ["x"], ["companyid", "year"], "companyid")
        for c in ["coef", "se", "ci_low", "ci_high", "ci90_low", "ci90_high"]:
            np.testing.assert_allclose(scaled[c], raw[c] * .1, atol=1e-12)
        np.testing.assert_allclose(scaled.p, raw.p)
        self.assertEqual(d0["sample_hash"], d1["sample_hash"])
        self.assertEqual(d1["sample_hash"], sample_hash(frame))

    def test_audit_detects_equal_size_different_samples(self):
        rows = pd.DataFrame([dict(regressors="tier1", y="outcome", window=1, lag=0,
                                 fe="year", transform="log", action_measure=a,
                                 complete_case_hash="same", sample_hash="same", n_obs=100,
                                 n_firms=20, winsorization_audit="{}")
                             for a in measures_for_cell(1, 0)])
        audit = validate_action_samples(rows)
        self.assertEqual(audit.n_action_measures.iloc[0], 3)
        rows.loc[1, "sample_hash"] = "different"
        with self.assertRaises(ValueError):
            validate_action_samples(rows)

    def test_sample_hash_excludes_fixed_effect_singletons(self):
        frame = self.frame.copy()
        frame["x"] = frame[flags_for("tier1", "outcome", {}, "share_total_chunk")[0]]
        frame["y"] = np.log(frame.outcome)
        singleton = frame.iloc[[0]].assign(companyid=1000)
        _, diag = fe_ols(pd.concat([frame, singleton], ignore_index=True), "y", ["x"],
                         ["companyid", "year"], "companyid")
        self.assertEqual(diag["n_obs"], len(frame))
        self.assertEqual(diag["sample_hash"], sample_hash(frame))

    def test_report_omits_shares_but_preserves_share_plot_support(self):
        rows = pd.DataFrame([dict(y="outcome", transform="log", regressors="tier1", fe="year",
                                 window=1, lag=k, regression_mode="separate", action_measure=a,
                                 model_dummy=action_terms(["tier1_S1_any"], a)[0],
                                 term=action_terms(["tier1_S1_any"], a)[0], coef=.1,
                                 ci_low=-.2, ci_high=.4, ci90_low=-.1, ci90_high=.3,
                                 n_obs=100, n_firms=20)
                             for a in measures_for_cell(1, 0) for k in [0, 1]])
        selected = canonical_rows(select_results(rows))
        self.assertEqual(len(selected), 1)
        self.assertEqual(set(selected.action_measure), {'dummy'})
        self.assertEqual(len(rows), 6)  # Report selection must not mutate saved results.
        self.assertEqual(set(selected.term), {"tier1_S1_any"})
        b = canonical_rows(rows[rows.action_measure.eq("share_total_chunk") & rows.lag.eq(1)])
        fig = paired_figure(b, ["tier1_S1_any"], limits=(-1, 2))
        try:
            self.assertEqual(fig.axes[0].get_xlim(), (-1, 2))
            self.assertIn("10 pp", fig._supxlabel.get_text())
        finally:
            plt.close(fig)
