"""Chunk-level boolean measures, built from extraction output by analysis-YAML conditions."""
from __future__ import annotations

import re

import pandas as pd

from carbontax.postprocessing.source_aligned import FIELDS, decode_actions
from carbontax.regression.panel_builder import FLAG_COLS

IDENTIFIER = re.compile(r'[a-z][a-z0-9_]*')  # measure/model names become panel column names


def check_identifier(name: str) -> None:
    if not IDENTIFIER.fullmatch(name) or '__' in name:  # '__' separates spec-name parts
        raise ValueError(f'Invalid identifier {name!r}: lowercase, digits, single underscores')


def validate_measures(measures: dict, definition: str) -> None:
    if not isinstance(measures, dict) or not measures:
        raise ValueError('measures must be a non-empty mapping')
    keys = {'legacy': {'legacy_flag', 'aggregation'}, 'source_aligned': {'where', 'aggregation'}}[definition]
    for name, spec in measures.items():
        check_identifier(name)
        if not isinstance(spec, dict) or set(spec) != keys:
            raise ValueError(f'{name}: a {definition} measure needs exactly {sorted(keys)}')
        if spec['aggregation'] != 'any':  # entries are mentions, not project counts
            raise ValueError(f'{name}: only aggregation "any" is supported')
        if definition == 'legacy':
            if spec['legacy_flag'] not in FLAG_COLS:
                raise ValueError(f'{name}: unknown legacy_flag {spec["legacy_flag"]!r}')
            continue
        # Every field is stated explicitly: a list of allowed values, or `all`.
        if set(spec['where']) != set(FIELDS):
            raise ValueError(f'{name}: where needs exactly {list(FIELDS)} (use `all` for no restriction)')
        for field, values in spec['where'].items():
            if values != 'all' and (not isinstance(values, list) or not values
                                    or set(values) - set(FIELDS[field]['enum'])):
                raise ValueError(f'{name}: {field} must be `all` or a list from {FIELDS[field]["enum"]}')


def matches(action: dict, where: dict) -> bool:
    # AND across fields, OR within a field — all on the same action.
    return all(values == 'all' or action[field] in values for field, values in where.items())


def build_measures(chunks: pd.DataFrame, measures: dict, definition: str) -> pd.DataFrame:
    if chunks.chunk_ids.isna().any() or chunks.chunk_ids.duplicated().any():
        raise ValueError('Chunk IDs must be present and unique')
    result = chunks[['filingId', 'chunk_ids', 'prompt_tokens']].copy()
    if definition == 'legacy':
        for name, spec in measures.items():
            # Explicit mapping: bool("False") would be True. Missing stays missing.
            source = chunks[spec['legacy_flag']]
            values = source.map({True: True, False: False, 'True': True, 'False': False})
            if (source.notna() & values.isna()).any():
                raise ValueError(f'Non-boolean values in {spec["legacy_flag"]}')
            result['measure_' + name] = values.astype('boolean')
        return result
    # Invalid/missing responses stay NA: unknown evidence must not become a zero.
    parsed = [decode_actions(cell) if status == 'valid' else None
              for cell, status in zip(chunks.actions_json, chunks.validation_status)]
    for name, spec in measures.items():
        result['measure_' + name] = pd.array(
            [pd.NA if actions is None else any(matches(a, spec['where']) for a in actions)
             for actions in parsed], dtype='boolean')
    return result
