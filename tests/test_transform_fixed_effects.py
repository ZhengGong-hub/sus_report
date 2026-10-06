import copy
import unittest

from carbontax.config import load_run_config
from carbontax.regression.regressor import Regressor


class TransformFixedEffectsTest(unittest.TestCase):
    def setUp(self):
        cfg = load_run_config("config/run_test_trucost.yaml")
        self.section = copy.deepcopy(cfg["regression"]["specs"])
        # Test a fixed fixture, independently of the user's current run settings.
        self.section["outcome_transform"] = ["log", "delta_log"]
        self.section["fixed_effects"] = {
            "log": [["companyid", "sector_year"]], "delta_log": [["sector_year"]]}

    def test_config_assigns_company_effects_only_to_log(self):
        reg = Regressor("test", self.section)
        self.assertEqual(reg.fixed_effects_by_transform["log"], [["companyid", "sector_year"]])
        self.assertEqual(reg.fixed_effects_by_transform["delta_log"], [["sector_year"]])
        self.assertEqual(reg.fixed_effects, [["companyid", "sector_year"], ["sector_year"]])

    def test_legacy_list_and_no_fixed_effects_supported(self):
        self.section["fixed_effects"] = [[], ["year"]]
        reg = Regressor("test", self.section)
        for t in reg.outcome_transforms:
            self.assertEqual(reg.fixed_effects_by_transform[t], [[], ["year"]])

    def test_missing_or_misspelled_transform_rejected(self):
        self.section["fixed_effects"] = {"log_level": [["companyid"]], "delta_log": [[]]}
        with self.assertRaisesRegex(ValueError, "outcome_transform keys"):
            Regressor("test", self.section)

    def test_flat_or_duplicate_sets_rejected(self):
        for sets in [["companyid", "sector_year"], [["year"], ["year"]]]:
            with self.subTest(sets=sets):
                self.section["fixed_effects"]["log"] = sets
                with self.assertRaises(ValueError):
                    Regressor("test", self.section)
