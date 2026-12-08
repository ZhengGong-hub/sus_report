"""One analysis experiment: saved extraction output → measures → panel → regressions. No model calls."""
from __future__ import annotations

from copy import deepcopy
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

import pandas as pd
import yaml

from carbontax.config import load_run_config
from carbontax.definitions.registry import load_definition
from carbontax.experiments.measures import build_measures, check_identifier, validate_measures
from carbontax.paths import analysis_dir, combined_ref, parsed_csv
from carbontax.regression.panel_builder import PanelBuilder
from carbontax.regression.regressor import Regressor
from carbontax.definitions.legacy.taxonomy import TIER1_BUCKETS

KEYS = {'experiment_id', 'extraction_config', 'settings_from', 'stop_after',
        'measures', 'models', 'sample', 'panel', 'regression'}
STOP_AFTER = ('validate', 'panel', 'regression')
SCOPES = list(TIER1_BUCKETS)  # outcome_scope values: S1, S2, S3U, S3D, CDR


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1 << 23), b''):
            h.update(block)
    return h.hexdigest()


def override(base: dict, changes: dict) -> dict:
    # Overrides may only change keys the base settings already define (typos fail loudly).
    result = deepcopy(base)
    for key, value in changes.items():
        if key not in result:
            raise KeyError(f'Unknown settings key: {key}')
        both_dicts = isinstance(value, dict) and isinstance(result[key], dict)
        result[key] = override(result[key], value) if both_dicts else value
    return result


def git_state() -> dict:
    # The copied source snapshot is authoritative; the commit is a convenience pointer.
    repo = Path(__file__).resolve().parents[3]  # the checkout this code runs from, not the cwd
    head = subprocess.run(['git', 'rev-parse', 'HEAD'], cwd=repo, capture_output=True, text=True)
    if head.returncode != 0:
        return {'git_commit': None, 'git_dirty': None}
    status = subprocess.run(['git', 'status', '--porcelain', '--', 'src', 'config'],
                            cwd=repo, capture_output=True, text=True, check=True)
    return {'git_commit': head.stdout.strip(), 'git_dirty': bool(status.stdout.strip())}


class Experiment:
    def __init__(self, config_path: str):
        self.config_path = Path(config_path)
        spec = yaml.safe_load(self.config_path.read_text())
        if not isinstance(spec, dict) or set(spec) != KEYS:
            raise KeyError(f'{config_path}: expected exactly {sorted(KEYS)}')
        check_identifier(spec['experiment_id'])
        if spec['stop_after'] not in STOP_AFTER:
            raise ValueError(f'stop_after must be one of {STOP_AFTER}')
        self.spec = spec
        self.extraction = load_run_config(spec['extraction_config'])
        self.run_name = self.extraction['run_name']
        self.destination = Path(analysis_dir(self.run_name, spec['experiment_id']))
        self.definition_name = self.extraction['extraction']['definition']
        validate_measures(spec['measures'], self.definition_name)
        self.families = self._families(spec['models'], spec['measures'])
        base = load_run_config(spec['settings_from'])['regression']
        self.panel_settings = override(base['panel'], spec['panel'])
        self.regression_settings = self._regression_settings(base['specs'])

    @staticmethod
    def _families(models: dict, measures: dict) -> dict:
        # Each model is one regression family; its measures share one right-hand side.
        # A list is used for every outcome; a {scope: [measures]} mapping picks the list by the
        # outcome's regression.specs.outcome_scope (e.g. scope_matched). A model named like a
        # built-in family (tier1, tier2, scope_matched) replaces it here and keeps its report label.
        if not isinstance(models, dict) or not models:
            raise ValueError('models must be a non-empty mapping')
        families = {}
        for name, members in models.items():
            check_identifier(name)
            scoped = isinstance(members, dict)
            for scope, listed in (members.items() if scoped else [(None, members)]):
                if scoped and scope not in SCOPES:
                    raise ValueError(f'model {name}: unknown scope {scope!r}; have {SCOPES}')
                if not isinstance(listed, list) or not listed or len(set(listed)) != len(listed):
                    raise ValueError(f'model {name}: expected a list of distinct measure names')
                if set(listed) - set(measures):
                    raise ValueError(f'model {name}: unknown measures {sorted(set(listed) - set(measures))}')
            # Panel terms follow the built-in families: <flag>_any (action_terms swaps the suffix for shares).
            terms = lambda ms: [f'measure_{m}_any' for m in ms]
            families[name] = {k: terms(v) for k, v in members.items()} if scoped else terms(members)
        return families

    def _regression_settings(self, base: dict) -> dict:
        if 'regressors' in self.spec['regression']:
            raise KeyError('regressors come from `models`; do not override them')
        sample = self.spec['sample']
        if set(sample) != {'start_year', 'end_year', 'minimum_firms'}:
            raise KeyError('sample needs exactly start_year, end_year, minimum_firms')
        settings = override(base, self.spec['regression'])
        settings.update(regressors=list(self.families), sample_start_year=sample['start_year'],
                        sample_end_year=sample['end_year'], minimum_firms=sample['minimum_firms'])
        if set(settings['window']) - set(self.panel_settings['windows']):
            raise ValueError('regression windows must be among panel windows')
        return settings

    def run(self) -> Path | None:
        if self.spec['stop_after'] == 'validate':
            print(f'{self.config_path}: valid; nothing read or written.')
            return None
        # Gate on the frozen definition only when real data is about to be used.
        definition = load_definition(self.extraction['extraction'])
        definition.verify_run(self.run_name)
        parsed, ref = Path(parsed_csv(self.run_name)), Path(combined_ref(self.run_name))
        if not parsed.exists() or not ref.exists():
            raise FileNotFoundError(f'{self.run_name} has no parsed output yet')
        if self.destination.exists():  # results are immutable: a new spec gets a new experiment_id
            raise FileExistsError(f'{self.destination} exists; choose a new experiment_id')

        measures = self._chunk_measures(parsed)
        self.destination.mkdir(parents=True)
        manifest = self._write_provenance(definition, [parsed, ref])
        PanelBuilder(self.run_name, self.panel_settings, self.extraction['data'],
                     chunk_frame=measures, flag_cols=[c for c in measures if c.startswith('measure_')],
                     output_dir=str(self.destination),
                     # Legacy semantics treat a missing flag as False; source-aligned keeps it missing.
                     preserve_missing=self.definition_name == 'source_aligned').run()
        if self.spec['stop_after'] == 'regression':
            Regressor(self.run_name, self.regression_settings, output_dir=str(self.destination),
                      families=self.families).run()
        manifest['status'] = f'complete_through_{self.spec["stop_after"]}'
        (self.destination / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
        return self.destination

    def _chunk_measures(self, parsed: Path) -> pd.DataFrame:
        columns = ['filingId', 'chunk_ids', 'prompt_tokens']
        columns += (['actions_json', 'validation_status'] if self.definition_name == 'source_aligned'
                    else sorted({m['legacy_flag'] for m in self.spec['measures'].values()}))
        chunks = pd.read_csv(parsed, usecols=columns, low_memory=False,
                             dtype={'filingId': 'string', 'chunk_ids': 'string'})
        return build_measures(chunks, self.spec['measures'], self.definition_name)

    def _write_provenance(self, definition, data_files: list[Path]) -> dict:
        d = self.destination
        shutil.copyfile(self.config_path, d / 'analysis.yaml')
        (d / 'resolved_config.json').write_text(json.dumps(
            {'extraction': self.extraction, 'panel': self.panel_settings,
             'regression': self.regression_settings, 'families': self.families}, indent=2) + '\n')
        shutil.copytree(Path(__file__).resolve().parents[1], d / 'source_snapshot' / 'carbontax',
                        ignore=shutil.ignore_patterns('__pycache__', '*.pyc'))
        for lockfile in ('pyproject.toml', 'uv.lock'):
            shutil.copyfile(lockfile, d / lockfile)
        regression, data = self.regression_settings, self.extraction['data']
        inputs = [self.config_path, Path(self.spec['extraction_config']), Path(self.spec['settings_from']),
                  *data_files, Path(data['output']['mapping_csv']), Path(data['input']['trucost_csv'])]
        if regression['factor_controls']:
            inputs += [Path(regression['factor_controls'][k]) for k in ('source_csv', 'lookup_csv')]
        if regression['sector_mapping_csv']:
            inputs.append(Path(regression['sector_mapping_csv']))
        manifest = {'status': 'started', **git_state(), 'definition': definition.name,
                    'definition_fingerprints': definition.fingerprints(),
                    'input_sha256': {str(p): sha256(p) for p in inputs}}
        (d / 'manifest.json').write_text(json.dumps(manifest, indent=2) + '\n')
        return manifest
