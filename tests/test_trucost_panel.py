"""Panel coverage and exact-year lag regressions; no external data required."""

import unittest
from unittest.mock import patch

import pandas as pd

from carbontax.regression.outcomes import OUTCOMES, TOTAL_REVENUE
from carbontax.regression.panel_builder import FLAG_COLS, PanelBuilder
from carbontax.regression.regressor import Regressor


class TrucostPanelTest(unittest.TestCase):
    def setUp(self):
        self.builder = PanelBuilder.__new__(PanelBuilder)
        self.builder.windows = [1, 3]
        self.builder.strict_report_date_match = False
        self.builder.trucost_csv = "unused.csv"
        self.builder.share_denominator = "all_chunks"
        self.builder.previous_year_extra = []
        self.builder.disclosed_max_score = 2.4
        self.builder.flag_cols = FLAG_COLS
        self.builder.preserve_missing = False
        self.tc = pd.DataFrame({
            "companyid": ["a"] * 5 + ["b", "c", "c"],
            "year": [2019, 2020, 2021, 2022, 2023, 2021, 2020, 2022],
        })
        for col in {TOTAL_REVENUE} | {c for cols in OUTCOMES.values() for c in cols.values()}:
            self.tc[col] = 10.0
        self.filings = pd.DataFrame({
            "filingId": ["matched", "unmatched"], "companyid": ["a", "b"],
            "year": [2020, 2021], "noOfPages": [10, 10],
            "n_chunks_total": [2, 2], "trucost_matched": [True, False],
        })
        self.chunks = pd.DataFrame({
            "filingId": ["matched", "unmatched"], "chunk_ids": ["1", "2"],
            "prompt_tokens": [100, 100],
            **{f: [i == 0, True] for i, f in enumerate(FLAG_COLS)},
        })

    def build(self):
        with patch("carbontax.regression.panel_builder.load_trucost", return_value=self.tc), \
             patch.object(self.builder, "_load_filings", return_value=self.filings), \
             patch.object(self.builder, "_load_chunks", return_value=self.chunks):
            return self.builder.build()

    def test_backbone_missing_measures_and_window_expiry(self):
        panel = self.build()
        self.assertEqual(len(panel), len(self.tc) * 2)
        self.assertFalse(panel.duplicated(["companyid", "year", "window"]).any())
        flag = f"{FLAG_COLS[0]}_any"
        for window in self.builder.windows:
            rows = panel[panel.window == window].set_index(["companyid", "year"])
            self.assertEqual(set(rows.index), set(self.tc.set_index(["companyid", "year"]).index))
            self.assertTrue(rows[OUTCOMES["S1"]["absolute"]].notna().all())
            self.assertEqual(rows.loc[("b", 2021), flag], 1)
            self.assertTrue(rows.loc[("b", 2021), "has_unmatched_reports"])
            self.assertFalse(rows.loc[("b", 2021), "report_measures_eligible"])
            self.assertTrue(pd.isna(rows.loc[("a", 2019), flag]))
            self.assertEqual(rows.loc[("a", 2020), flag], 1)
            self.assertEqual(rows.loc[("a", 2020), f"{FLAG_COLS[1]}_any"], 0)
            self.assertEqual(rows.loc[("a", 2020), f"{FLAG_COLS[0]}_share"], 0.5)
            self.assertEqual(rows.loc[("a", 2020), f"{FLAG_COLS[0]}_share_total_chunk"], 0.5)
            self.assertEqual(rows.loc[("a", 2020), f"{FLAG_COLS[0]}_share_filtered_chunk"], 1.)
            self.assertEqual(rows.loc[("a", 2020), f"{FLAG_COLS[1]}_share_filtered_chunk"], 0.)
            self.assertTrue(pd.isna(rows.loc[("a", 2019), f"{FLAG_COLS[0]}_share_total_chunk"]))
            self.assertTrue(pd.isna(rows.loc[("a", 2019), f"{FLAG_COLS[0]}_share_filtered_chunk"]))
            self.assertTrue(pd.isna(rows.loc[("a", 2023), flag]))
            if window == 3:
                self.assertEqual(rows.loc[("a", 2022), flag], 1)
                self.assertTrue(rows.loc[("a", 2022), "report_measures_eligible"])
            else:
                self.assertTrue(pd.isna(rows.loc[("a", 2021), flag]))

    def test_lag_uses_report_without_current_report_and_respects_year_gaps(self):
        panel = self.build()
        rows = panel[panel.window == 1]
        flag = f"{FLAG_COLS[0]}_any"
        lagged = Regressor._apply_lag(rows, [flag, "n_chunks", "report_measures_eligible"],
                                      1, source=rows)
        self.assertEqual(len(lagged), len(rows))
        lagged = lagged.set_index(["companyid", "year"])
        self.assertEqual(lagged.loc[("a", 2021), flag], 1)
        self.assertEqual(lagged.loc[("a", 2021), "n_chunks"], 1)
        self.assertTrue(lagged.loc[("a", 2021), "report_measures_eligible"])
        self.assertFalse(rows.set_index(["companyid", "year"]).loc[
            ("a", 2021), "report_measures_eligible"])
        self.assertTrue(pd.isna(lagged.loc[("a", 2022), flag]))
        self.assertTrue(pd.isna(lagged.loc[("c", 2022), TOTAL_REVENUE + "_prev"]))

    def test_no_aligned_reports_still_preserves_outcomes(self):
        self.filings["trucost_matched"] = False
        panel = self.build()
        self.assertEqual(len(panel), len(self.tc) * 2)
        self.assertTrue(panel.report_measures_available.any())
        self.assertTrue(panel.loc[panel.report_measures_available, "has_unmatched_reports"].all())
        self.assertFalse(panel.report_measures_eligible.any())
        self.assertTrue(panel[OUTCOMES["S1"]["absolute"]].notna().all())

    def test_strict_matching_is_optional(self):
        self.builder.strict_report_date_match = True
        self.filings["trucost_matched"] = False
        panel = self.build()
        self.assertFalse(panel.report_measures_available.any())
        self.assertTrue(panel[f"{FLAG_COLS[0]}_any"].isna().all())
        self.assertTrue(panel[OUTCOMES["S1"]["absolute"]].notna().all())

    def test_mixed_reports_preserve_flags_and_exposure(self):
        self.filings.loc[1, ["companyid", "year"]] = ["a", 2020]
        panel = self.build()
        row = panel[(panel.companyid == "a") & (panel.year == 2020) & (panel.window == 1)].iloc[0]
        self.assertEqual(row[f"{FLAG_COLS[1]}_any"], 1)
        self.assertEqual(row.n_chunks, 2)
        self.assertEqual(row.n_unmatched_filings, 1)
        self.assertTrue(row.anchor_matched)
        self.assertTrue(row.report_measures_eligible)

    def test_explicit_shares_independent_of_legacy_denominator(self):
        total_alias = self.build()
        self.builder.share_denominator = "keyword_chunks"
        filtered_alias = self.build()
        for flag in FLAG_COLS:
            for suffix in ["_share_total_chunk", "_share_filtered_chunk"]:
                pd.testing.assert_series_equal(total_alias[flag+suffix], filtered_alias[flag+suffix])
            pd.testing.assert_series_equal(filtered_alias[flag+"_share"],
                                            filtered_alias[flag+"_share_filtered_chunk"], check_names=False)

    def test_shares_pool_counts_not_report_percentages(self):
        self.filings.loc[1, ["companyid", "year", "n_chunks_total"]] = ["a", 2020, 8]
        row = self.build().query("companyid == 'a' and year == 2020 and window == 1").iloc[0]
        self.assertAlmostEqual(row[FLAG_COLS[0]+"_share_total_chunk"], 2/10)
        self.assertAlmostEqual(row[FLAG_COLS[0]+"_share_filtered_chunk"], 2/2)


if __name__ == "__main__":
    unittest.main()
