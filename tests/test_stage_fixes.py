import os
import tempfile
import unittest
from unittest.mock import patch

import pandas as pd

from carbontax.acquire_pdfs import CONFIG_PATH as ACQUIRE_CONFIG
from carbontax.acquire_pdfs import download_pdf_file, mapping
from carbontax.config import load_run_config
from carbontax.paths import regression_tables_dir
from carbontax.regression.regressor import Regressor


class AcquireConfigTest(unittest.TestCase):
    def test_both_mains_read_the_stage_config(self):
        cfg = load_run_config(ACQUIRE_CONFIG)
        for module in (download_pdf_file, mapping):
            with self.subTest(module=module.__name__), \
                    patch.object(module, "load_run_config", return_value=cfg) as load:
                # stop right after the config read: these mains call a paid API / scan disk
                stop = "PdfAcquirer" if module is download_pdf_file else "aggregate_mapping"
                with patch.object(module, stop, side_effect=RuntimeError("stop")), \
                        patch.object(download_pdf_file, "setup_logging"):
                    with self.assertRaisesRegex(RuntimeError, "stop"):
                        module.main()
                load.assert_called_once_with(ACQUIRE_CONFIG)


class StaleSpecFolderTest(unittest.TestCase):
    def test_folders_from_an_earlier_config_are_flagged(self):
        cfg = load_run_config("config/run_test_trucost.yaml")
        reg = Regressor("test", cfg["regression"]["specs"])
        table = pd.DataFrame([{"regressors": "tier1", "y": "outcome", "window": 1, "lag": 0,
                               "fe": "companyid+year", "transform": "log", "action_measure": a,
                               "regression_mode": m}
                              for a in ("dummy", "share_total_chunk") for m in ("pooled", "separate")])
        with tempfile.TemporaryDirectory() as tmp:
            reg.run_name = tmp
            root = regression_tables_dir(tmp)
            leftovers = {"old_outcome/log/tier1/w1__lag0__fe_companyid-year": "results_pooled.csv",
                         "older/log/tier1/w1__lag0__fe_none": "results.csv",
                         "_legacy/x": "results_pooled.csv"}  # _legacy is deliberately archived
            for folder, name in leftovers.items():
                os.makedirs(os.path.join(root, folder))
                open(os.path.join(root, folder, name), "w").close()
            with patch.object(Regressor, "_mode_summary", return_value=""), \
                    self.assertLogs("carbontax.regression.regressor", "WARNING") as logs:
                reg._write_spec_folders(table)
        warning = "\n".join(logs.output)
        self.assertIn("2 spec folder(s)", warning)
        self.assertIn("old_outcome", warning)
        self.assertIn("older", warning)
        self.assertNotIn("_legacy", warning)


if __name__ == "__main__":
    unittest.main()
