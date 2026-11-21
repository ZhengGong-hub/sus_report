"""Frozen V1/V2 boolean flattening semantics."""
import ast
import pandas as pd
from carbontax.definitions.legacy.taxonomy import MEASURE_IDS, GOVERNANCE_FLAGS, TIER1_BUCKETS

def _parse_dict_cell(v: object) -> dict:
    # batch output stores dicts as Python reprs (single quotes, True/False),
    # so ast.literal_eval is the right parser; a malformed cell raises (fail fast)
    if pd.isna(v) or v == "":
        return {}
    if isinstance(v, dict):
        return v
    return ast.literal_eval(str(v))


def flatten_row(row: pd.Series) -> dict:
    """One output row → flat boolean columns: tier1_*, tier2_*, governance_*."""
    t1  = _parse_dict_cell(row.get("tier1",      {}))
    t2  = _parse_dict_cell(row.get("tier2",      {}))
    gov = _parse_dict_cell(row.get("governance", {}))

    flat: dict = {}
    for bucket in TIER1_BUCKETS:
        flat[f"tier1_{bucket}"] = t1.get(bucket)
    for mid in MEASURE_IDS:
        flat[f"tier2_{mid}"] = t2.get(mid)
    for flag in GOVERNANCE_FLAGS:
        flat[f"governance_{flag}"] = gov.get(flag)
    return flat

