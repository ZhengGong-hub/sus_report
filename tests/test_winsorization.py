import unittest

import pandas as pd

from carbontax.regression.regressor import winsorize


class WinsorizationTest(unittest.TestCase):
    def test_caps_both_tails_without_trimming_or_changing_dummies(self):
        frame = pd.DataFrame({"dep_y": range(101), "dummy": [0] * 100 + [1]})
        capped, audit = winsorize(frame, ["dep_y"], 0.01)
        self.assertEqual(len(capped), 101)
        self.assertEqual(capped.dep_y.min(), 1)
        self.assertEqual(capped.dep_y.max(), 99)
        self.assertEqual(audit["dep_y"]["n_capped"], 2)
        pd.testing.assert_series_equal(frame.dummy, capped.dummy)
        self.assertEqual(frame.dep_y.max(), 100)

    def test_each_continuous_variable_has_its_own_cutoffs(self):
        frame = pd.DataFrame({"dep_y": range(101), "control": range(0, 1010, 10)})
        capped, audit = winsorize(frame, ["dep_y", "control"], 0.01)
        self.assertEqual(capped.control.min(), 10)
        self.assertEqual(capped.control.max(), 990)
        self.assertEqual(audit["control"]["n_capped"], 2)

    def test_zero_disables_winsorization(self):
        frame = pd.DataFrame({"dep_y": [-100, 0, 100]})
        capped, audit = winsorize(frame, ["dep_y"], 0)
        pd.testing.assert_frame_equal(frame, capped)
        self.assertEqual(audit, {})
