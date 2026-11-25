import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import PropertyMock, patch

import pandas as pd

from carbontax.definitions.registry import load_definition
from carbontax.definitions.legacy.taxonomy import build_combined_schema, build_combined_system_prompt
from carbontax.postprocessing.legacy import flatten_row
from carbontax.config import load_run_config
from carbontax.prepare_batch_input.preparer import BatchInputPreparer


class DefinitionsTest(unittest.TestCase):
    def test_legacy_matches_historical_builders(self):
        d = load_definition()
        self.assertEqual(d.prompt, build_combined_system_prompt())
        self.assertEqual(d.schema, build_combined_schema())

    def test_run_ids_share_definition(self):
        for run in ('test_trucost','trucost_v1','trucost_v2'):
            cfg = load_run_config(f'config/run_{run}.yaml')
            self.assertEqual(load_definition(cfg['extraction']).name, 'legacy')

    def test_draft_and_wrong_processor_fail(self):
        with self.assertRaisesRegex(ValueError, 'draft'):
            load_definition(load_run_config('config/run_trucost_v3.yaml')['extraction'])
        with self.assertRaisesRegex(ValueError, 'must match'):
            load_definition({'definition':'legacy','postprocessor':'source_aligned'})

    def test_legacy_preserves_disagreement_and_missing(self):
        # Historical broad S1 must not be silently recomputed from Tier 2.
        flat = flatten_row(pd.Series({'tier1': "{'S1': False}",
            'tier2': "{'energy_efficiency': True}", 'governance': '{}'}))
        self.assertIs(flat['tier1_S1'], False)
        self.assertIs(flat['tier2_energy_efficiency'], True)
        self.assertIsNone(flat['tier2_fuel_switching'])

    def test_manifest_freezes_settings_and_processor(self):
        d = load_definition()
        with tempfile.TemporaryDirectory() as td:
            previous = os.getcwd()
            try:
                os.chdir(td)
                d.freeze_run('test', {'model':'example'})
                d.verify_run('test')
                manifest = Path('batch_folder/test/definition_manifest.json')
                self.assertEqual(json.loads(manifest.read_text())['definition'], 'legacy')
                self.assertEqual(Path('batch_folder/test/definition_snapshot/prompt.txt').read_text(),d.prompt)
                with self.assertRaisesRegex(ValueError, 'settings changed'):
                    d.freeze_run('test', {'model':'different'})
                with patch.object(d,'fingerprints',return_value={}):
                    with self.assertRaisesRegex(ValueError, 'changed'):
                        d.verify_run('test')
            finally:
                os.chdir(previous)

    def test_empty_selection_does_not_silently_fall_back_to_legacy(self):
        with self.assertRaisesRegex(ValueError, 'requires definition'):
            load_definition({})

    def test_new_nonlegacy_definition_can_create_first_manifest(self):
        # A future ready definition needs to create its manifest before verifying it.
        definition = load_definition()
        legacy_processor = definition.processor_path
        definition.name = 'future_ready'
        with tempfile.TemporaryDirectory() as td:
            previous = os.getcwd()
            try:
                os.chdir(td)
                with patch.object(type(definition), 'processor_path',
                                  new_callable=PropertyMock, return_value=legacy_processor):
                    with self.assertRaisesRegex(ValueError, 'no pinned'):
                        definition.verify_run('fresh')
                    definition.freeze_run('fresh', {'model': 'example'})
                    definition.verify_run('fresh')
                    definition.freeze_run('fresh', {'model': 'example'})
            finally:
                os.chdir(previous)

    def test_existing_shards_are_never_removed(self):
        prep = BatchInputPreparer.__new__(BatchInputPreparer)
        prep.run_name = 'test'
        with tempfile.TemporaryDirectory() as td:
            with patch('carbontax.prepare_batch_input.preparer.batch_files_dir',return_value=td):
                f = Path(td)/'batch_000.jsonl'
                f.write_text('historical requests')
                with self.assertRaises(FileExistsError):
                    prep._freeze_definition()
                self.assertEqual(f.read_text(),'historical requests')

if __name__ == '__main__':
    unittest.main()
