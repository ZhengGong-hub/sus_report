import unittest
from unittest.mock import patch

import numpy as np
import pandas as pd

from carbontax.config import load_run_config
from carbontax.regression.regressor import Regressor, REGRESSOR_SETS


class RegressionModesTest(unittest.TestCase):
    def test_separate_models_use_one_dummy_and_retain_controls(self):
        cfg = load_run_config("config/run_test_trucost.yaml")
        reg = Regressor("test", cfg["regression"]["specs"])
        reg.controls = ["log_n_chunks"]
        reg.outcome_transforms = ["log"]
        reg.cluster = None
        rng = np.random.default_rng(7)
        flags = REGRESSOR_SETS["tier1"]
        frame = pd.DataFrame({
            "companyid": np.repeat(np.arange(20), 6), "year": np.tile(np.arange(2010, 2016), 20),
            "window": 1, "n_filings": 1, "n_chunks": rng.integers(5, 50, 120),
            "report_measures_eligible": True, "outcome": np.exp(rng.normal(size=120)),
            **{f: rng.integers(0, 2, 120) for f in flags},
        })
        calls = []
        def estimate(d, y, rhs, fe, cluster):
            calls.append((d.copy(), list(rhs)))
            terms = pd.DataFrame({"term": rhs, "coef": 1., "se": .1, "p": .02,
                                  "t": 10., "ci_low": .8, "ci_high": 1.2})
            return terms, {"n_obs": len(d), "n_firms": d.companyid.nunique(),
                           "n_collinear": 0, "collinear": "", "fe": "none", "vcov": "HC1",
                           "r2_within": .1}
        with patch("carbontax.regression.regressor.fe_ols", side_effect=estimate):
            rows = reg._estimate(frame, "outcome", "tier1", 1, 0, [], "log", "both")
        self.assertEqual(len(calls), 6)
        self.assertEqual(calls[0][1], flags + ["log_n_chunks"])
        for (sample, rhs), flag in zip(calls[1:], flags):
            self.assertEqual(rhs, [flag, "log_n_chunks"])
            pd.testing.assert_frame_equal(sample, calls[0][0])
        result = pd.DataFrame(rows)
        separate = result[result.regression_mode == "separate"]
        self.assertEqual(set(separate.model_dummy), set(flags))
        self.assertEqual(len(separate[separate.term == "log_n_chunks"]), 5)
        self.assertEqual(len(separate[separate.term == separate.model_dummy]), 5)
        summary = reg._mode_summary("tier1", "outcome", 1, 0, "none", separate, "separate")
        self.assertIn("there is no joint R²", summary)
        self.assertEqual(summary.count("## Model:"), 5)
