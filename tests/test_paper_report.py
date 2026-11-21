import unittest
from pathlib import Path

import pandas as pd

from carbontax.regression.paper_report import select_results, measure_rows, table_tex, tex, paired_figure
import matplotlib.pyplot as plt


class PaperReportTest(unittest.TestCase):
    def test_paper_sections_and_front_matter_order(self):
        main = (Path(__file__).resolve().parents[1] / 'paper/main.tex').read_text()
        tokens = [r'\maketitle', r'\tableofcontents', 'sections/introduction.tex',
                  'sections/literature.tex', 'sections/data_methods.tex', 'paper_data.tex',
                  'sections/empirical_strategy.tex', 'paper_methods.tex', 'paper_results.tex',
                  'sections/conclusion.tex']
        positions = [main.index(t) for t in tokens]
        self.assertEqual(positions, sorted(positions))

    def frame(self):
        return pd.DataFrame([
            dict(y="outcome", transform=t, regressors="tier1", fe="companyid+year" if t == 'log' else 'sector+year',
                 window=w, lag=lag, regression_mode=mode, model_dummy=dummy, term=term,
                 coef=.125, se=.025, p=.012, r2_within=r2)
            for w in [1, 3] for lag in [0, 1, 2]
            for t in ['log', 'delta_log']
            for mode, dummy, term, r2 in [
                ("pooled", "joint", "tier1_S1_any", .4),
                ("separate", "tier1_S1_any", "tier1_S1_any", .2),
                ("separate", "tier1_S1_any", "control_debt", .2)]])

    def test_selection_and_measure_filter(self):
        selected = select_results(self.frame())
        self.assertEqual(len(selected), 6)
        self.assertEqual(set(selected.window), {1})
        self.assertEqual(set(selected.lag), {1})
        self.assertEqual(len(measure_rows(selected)), 4)

    def test_duplicate_rejected(self):
        frame = self.frame()
        with self.assertRaises(ValueError):
            select_results(pd.concat([frame, frame[frame.lag.eq(1)].iloc[:1]]))

    def test_ambiguous_fixed_effect_pair_rejected(self):
        frame = self.frame()
        extra = frame[frame.lag.eq(1) & frame['transform'].eq('log')].assign(fe='year')
        with self.assertRaisesRegex(ValueError, 'one FE specification'):
            select_results(pd.concat([frame, extra]))

    def test_share_only_results_do_not_silently_produce_empty_pdf(self):
        frame = self.frame().assign(action_measure='share_total_chunk')
        with self.assertRaisesRegex(ValueError, 'No dummy results'):
            select_results(frame)

    def test_table_separate_r2_and_filtered_terms(self):
        b = select_results(self.frame())
        text = table_tex(b[b['transform'] == 'log'], ["tier1_S1_any", "tier1_S2_any"])
        self.assertIn("0.1250** (0.0250)", text)
        self.assertIn("0.2000", text)
        self.assertNotIn("0.4000", text)
        self.assertIn("S2 & -- & -- & -- & -- & --", text)
        self.assertNotIn("control_debt", text)

    def test_latex_escaping(self):
        self.assertEqual(tex("a_b & 1%"), r"a\_b \& 1\%")

    def test_paired_axes_share_limits_and_show_labels_once(self):
        b = select_results(self.frame()).assign(ci_low=-.2, ci_high=.3,
                                               ci90_low=-.1, ci90_high=.2,
                                               n_obs=100, n_firms=20)
        b.loc[b['transform'] == 'delta_log', 'ci_high'] = .8
        fig = paired_figure(b, ['tier1_S1_any', 'tier1_S2_any'])
        try:
            fig.canvas.draw()
            left, right = fig.axes
            self.assertAlmostEqual(fig.get_figwidth(), 8.5)
            self.assertAlmostEqual(left.get_position().x0 * fig.get_figwidth(), 2.38)
            self.assertEqual(left.get_xlim(), right.get_xlim())
            self.assertGreater(left.get_xlim()[1], .8)
            self.assertEqual(left.get_ylim(), right.get_ylim())
            self.assertTrue(left.get_yticklabels())
            self.assertFalse(right.get_yticklabels())
            self.assertEqual(len(fig.legends), 1)
            self.assertIn('(a) Log level | Lag 1', left.get_title())
            self.assertIn('(b) Change in log | Lag 1', right.get_title())
            self.assertIn('Company + year FE', left.get_title())
            self.assertIn('Sector + year FE', right.get_title())
            self.assertTrue(any(t.get_text() == 'not estimated' for t in right.texts))
        finally:
            plt.close(fig)
