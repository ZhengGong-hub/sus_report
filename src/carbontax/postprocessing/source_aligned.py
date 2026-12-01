"""Validate source-aligned action assignments; raw labels are kept, never rewritten."""
from __future__ import annotations

import ast
import json
from pathlib import Path

import pandas as pd

DIRECTORY = Path(__file__).resolve().parents[1] / 'definitions' / 'source_aligned'
SCHEMA = json.loads((DIRECTORY / 'schema.json').read_text())['schema']
FIELDS = SCHEMA['properties']['actions']['items']['properties']  # tier1, tier2, actor, implementation, source_type
MEASURE_SCOPE = json.loads((DIRECTORY / 'taxonomy.json').read_text())['measure_scope']


def action_errors(actions: object) -> str:
    # '' = valid. One bad entry invalidates the whole response: partial evidence is not evidence.
    if not isinstance(actions, list):
        return 'actions must be a list'
    for index, action in enumerate(actions):
        if not isinstance(action, dict) or set(action) != set(FIELDS):
            return f'entry {index}: expected exactly {list(FIELDS)}'
        for field, spec in FIELDS.items():
            if action[field] not in spec['enum']:
                return f'entry {index}: invalid {field}={action[field]!r}'
        if action['tier1'] != MEASURE_SCOPE[action['tier2']]:
            return f'entry {index}: tier1/tier2 mismatch'
    return ''


def decode_actions(cell: str) -> list[dict]:
    # Cells are Python reprs or JSON; both are literals (string-only values), so one safe parser.
    # A syntactically malformed cell raises, as in the legacy postprocessor.
    actions = ast.literal_eval(cell)
    error = action_errors(actions)
    if error:
        raise ValueError(f'Invalid saved actions: {error}')
    return actions


def flatten_row(row: pd.Series) -> dict:
    raw = row.get('actions')
    if pd.isna(raw):
        return {'actions_json': None, 'validation_status': 'missing', 'validation_error': 'no actions'}
    actions = ast.literal_eval(raw)  # regulated CSV cell: always a string when present
    error = action_errors(actions)
    if error:
        return {'actions_json': None, 'validation_status': 'invalid', 'validation_error': error}
    # Duplicate assignments carry no extra information under `any` aggregation.
    unique = [dict(t) for t in dict.fromkeys(tuple(a.items()) for a in actions)]
    return {'actions_json': json.dumps(unique, ensure_ascii=False),
            'validation_status': 'valid', 'validation_error': ''}
