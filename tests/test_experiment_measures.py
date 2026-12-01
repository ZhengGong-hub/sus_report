import unittest

import pandas as pd

from carbontax.experiments.measures import build_measures, validate_measures
from carbontax.postprocessing.source_aligned import flatten_row

ACTION = {'tier1': 'S1', 'tier2': 'fuel_switching', 'actor': 'own_operations',
          'implementation': 'newly_operational', 'source_type': 'stationary_combustion'}
ALL = {'tier1': 'all', 'tier2': 'all', 'actor': 'all', 'implementation': 'all', 'source_type': 'all'}


class SourceAlignedMeasuresTest(unittest.TestCase):
    def chunks(self):
        rows = [repr([ACTION, ACTION]),                       # valid, duplicated
                repr([dict(ACTION, tier1='S2')]),             # tier1/tier2 mismatch → invalid
                repr([]),                                     # valid, no actions
                float('nan')]                                 # no response → missing
        flat = pd.DataFrame([flatten_row(pd.Series({'actions': r})) for r in rows])
        return pd.concat([pd.DataFrame({'filingId': 'f', 'chunk_ids': list('abcd'), 'prompt_tokens': 1}), flat], axis=1)

    def test_validation_statuses_and_dedupe(self):
        chunks = self.chunks()
        self.assertEqual(chunks.validation_status.tolist(), ['valid', 'invalid', 'valid', 'missing'])
        self.assertEqual(chunks.actions_json[0].count('fuel_switching'), 1)

    def test_conditions_and_missing_evidence(self):
        measures = {'s1_new': {'where': dict(ALL, tier1=['S1'], implementation=['newly_operational']), 'aggregation': 'any'},
                    'other_party': {'where': dict(ALL, actor=['other_parties']), 'aggregation': 'any'}}
        validate_measures(measures, 'source_aligned')
        out = build_measures(self.chunks(), measures, 'source_aligned')
        self.assertEqual(out.measure_s1_new.tolist(), [True, pd.NA, False, pd.NA])
        self.assertEqual(out.measure_other_party.tolist(), [False, pd.NA, False, pd.NA])

    def test_every_field_must_be_explicit(self):
        partial = {k: v for k, v in ALL.items() if k != 'source_type'}
        with self.assertRaises(ValueError):
            validate_measures({'m': {'where': partial, 'aggregation': 'any'}}, 'source_aligned')
        with self.assertRaises(ValueError):
            validate_measures({'m': {'where': dict(ALL, actor=['nobody']), 'aggregation': 'any'}}, 'source_aligned')


class ExperimentReportTest(unittest.TestCase):
    def test_paper_report_keeps_experiment_terms(self):
        from carbontax.regression.paper_report import measure_rows
        block = pd.DataFrame({'term': ['measure_s1_any', 'log_n_chunks'], 'regression_mode': 'pooled', 'model_dummy': None})
        self.assertEqual(measure_rows(block).term.tolist(), ['measure_s1_any'])


class ScopedFamilyTest(unittest.TestCase):
    def test_scope_matched_family_follows_outcome_scope(self):
        from carbontax.regression.regressor import flags_for
        families = {'scope_matched': {'S1': ['measure_a_any'], 'S2': ['measure_b_any']}}
        scope = {'y1': 'S1', 'y2': 'S2', 'y3': 'S3D'}
        self.assertEqual(flags_for('scope_matched', 'y1', scope, custom_regressors=families), ['measure_a_any'])
        self.assertEqual(flags_for('scope_matched', 'y3', scope, custom_regressors=families), [])
        self.assertEqual(flags_for('scope_matched', 'other', scope, custom_regressors=families), [])


if __name__ == '__main__':
    unittest.main()
