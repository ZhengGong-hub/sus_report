import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
import pandas as pd

from carbontax.config import load_run_config
from carbontax.regression.factor_controls import FactorControls
from carbontax.regression.regressor import Regressor, REGRESSOR_SETS


class FactorControlsTest(unittest.TestCase):
    def test_asof_priority_tolerance_and_no_fanout(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            pd.DataFrame([[12, "Debt", "control_debt"], [30, "Cash", "control_cash"]],
                         columns=["factorid", "factorname", "column_name"]).to_csv(root / "lookup.csv", index=False)
            records = [
                ["a", "2016-12-31", "02", 12, "Debt", 99],
                ["a", "2016-12-31", "01", 12, "Debt", 1],
                ["a", "2016-12-31", "01", 12, "Debt", 2],
                ["a", "2017-01-01", "01", 12, "Debt", 100],
                ["b", "2016-12-31", "03", 12, "Debt", 3],
                ["b", "2016-12-31", "02", 12, "Debt", 4],
                ["c", "2016-10-02", "01", 12, "Debt", 5],  # exactly 90 days
                ["d", "2016-10-01", "01", 12, "Debt", 6],  # 91 days
                ["e", "2016-12-31", "01", 12, "Debt", np.nan],
                ["e", "2016-12-31", "02", 12, "Debt", 7],
                ["e", "2016-11-30", "01", 12, "Debt", 8],
                ["a", "2016-11-30", "01", 30, "Cash", 9],
            ]
            pd.DataFrame(records, columns=["COMPANYID", "ASOFDATE", "IID", "FACTORID", "FACTORNAME", "FACTORVALUE"]).to_csv(root / "source.csv", index=False)
            factors = FactorControls({"source_csv": str(root / "source.csv"),
                                      "lookup_csv": str(root / "lookup.csv"),
                                      "names": ["Debt", "Cash"], "tolerance_days": 90,
                                      "cutoff": "two_years_prior_calendar_year_end",
                                      "preferred_iid": "01", "duplicate_fallback": "first_source_row"})
            panel = pd.DataFrame({"companyid": list("abcde") * 2, "year": 2018,
                                  "window": [1]*5+[3]*5})
            attached, annual, coverage = factors.attach(panel)
            self.assertEqual(len(attached), len(panel))
            self.assertEqual(len(annual), 5)
            self.assertFalse(attached.duplicated(["companyid", "year", "window"]).any())
            annual = annual.set_index("companyid")
            self.assertEqual(annual.loc["a", "control_debt"], 1)
            self.assertEqual(annual.loc["b", "control_debt"], 3)
            self.assertEqual(annual.loc["b", "control_debt__iid"], "03")
            self.assertEqual(annual.loc["c", "control_debt__age_days"], 90)
            self.assertTrue(annual.factor_cutoff_date.eq(pd.Timestamp("2016-12-31")).all())
            self.assertEqual(annual.loc["d", "control_debt"], 4.25)
            self.assertTrue(pd.isna(annual.loc["d", "control_debt__observed"]))
            self.assertTrue(pd.isna(annual.loc["d", "control_debt__source_date"]))
            self.assertEqual(annual.loc["d", "control_debt__imputed"], 1)
            self.assertEqual(annual.loc["a", "control_debt__imputed"], 0)
            self.assertEqual(annual.loc["e", "control_debt"], 8)
            self.assertEqual(annual.loc["a", "control_cash"], 9)
            self.assertEqual(annual.loc["a", "control_cash__age_days"], 31)
            self.assertEqual(coverage.matched.tolist(), [4, 1])
            self.assertEqual(coverage.mean_imputed.tolist(), [1, 4])
            self.assertEqual(coverage.missing_after_imputation.tolist(), [0, 0])
            legacy = FactorControls({**factors.config, "cutoff": "previous_calendar_year_end"})
            old, _ = legacy.annual(panel.assign(year=2017))
            pd.testing.assert_frame_equal(old.set_index("companyid").drop(columns="year"),
                                          annual.drop(columns="year"))

    def test_mean_is_year_specific_and_never_uses_future_donors(self):
        annual = pd.DataFrame({"year": [2015, 2016, 2016, 2017, 2017],
                               "factor_cutoff_date": pd.to_datetime([
                                   "2014-12-31", "2015-12-31", "2015-12-31",
                                   "2016-12-31", "2016-12-31"]),
                               "control_test": [np.nan, 2., np.nan, 100., np.nan]})
        FactorControls.fill_annual_mean(annual, "control_test")
        self.assertTrue(pd.isna(annual.loc[0, "control_test"]))
        self.assertEqual(annual.loc[2, "control_test"], 2.)
        self.assertEqual(annual.loc[4, "control_test"], 100.)
        self.assertEqual(annual.control_test__imputed.tolist(), [1, 0, 1, 0, 1])

    def test_factors_not_relagged_and_missing_dropped_in_both_modes(self):
        config = load_run_config("config/run_test_trucost.yaml")["regression"]["specs"]
        reg = Regressor("test", config)
        reg.controls = ["log_n_chunks", "control_debt_to_assets_ratio",
                        "control_debt_to_assets_ratio__imputed"]
        reg.cluster = None
        rng = np.random.default_rng(9)
        flags = REGRESSOR_SETS["tier1"]
        frame = pd.DataFrame({"companyid": np.repeat(np.arange(20), 6),
                              "year": np.tile(np.arange(2010, 2016), 20), "window": 1,
                              "n_filings": 1, "n_chunks": rng.integers(5, 50, 120),
                              "report_measures_eligible": True, "outcome": np.exp(rng.normal(size=120)),
                              **{f: rng.integers(0, 2, 120) for f in flags}})
        frame["control_debt_to_assets_ratio"] = frame.year.astype(float)
        frame["control_debt_to_assets_ratio__imputed"] = frame.year.eq(2014).astype(float)
        frame.loc[frame.year == 2013, "control_debt_to_assets_ratio"] = np.nan
        calls = []
        def estimate(d, y, rhs, fe, cluster):
            calls.append((d.copy(), rhs))
            return pd.DataFrame({"term": rhs, "coef": 1., "se": .1, "p": .02, "t": 10.,
                                 "ci_low": .8, "ci_high": 1.2}), {
                "n_obs": len(d), "n_firms": d.companyid.nunique(), "n_collinear": 0,
                "collinear": "", "fe": "none", "vcov": "HC1", "r2_within": .1}
        with patch("carbontax.regression.regressor.fe_ols", side_effect=estimate):
            reg._estimate(frame, "outcome", "tier1", 1, 1, [], "log", "both")
        self.assertEqual(len(calls), 6)
        for d, rhs in calls:
            self.assertEqual(len(d), 80)
            self.assertTrue(d.control_debt_to_assets_ratio.eq(d.year).all())
            self.assertNotIn(2013, d.year.tolist())
            self.assertIn(2014, d.year.tolist())
            self.assertIn("control_debt_to_assets_ratio", rhs)
            self.assertIn("control_debt_to_assets_ratio__imputed", rhs)
            self.assertTrue(d.control_debt_to_assets_ratio__imputed.eq(d.year.eq(2014)).all())
            expected = frame.assign(year=frame.year+1)[["companyid", "year", "n_chunks"]]
            check = d.merge(expected, on=["companyid", "year"], suffixes=("", "_previous"))
            np.testing.assert_allclose(check.log_n_chunks, np.log(check.n_chunks_previous))
            pd.testing.assert_frame_equal(d, calls[0][0])
