"""Flatten the downloaded batch output into one analysis-ready CSV row per chunk."""

from __future__ import annotations

import logging
import os
import re

import pandas as pd

from carbontax.paths import combined_ref, output_csv, parsed_csv
# Compatibility import for callers of the historical flattening helper.
from carbontax.postprocessing.legacy import flatten_row
from carbontax.definitions.registry import load_definition

logger = logging.getLogger(__name__)

# control characters that Excel/openpyxl reject in cell values
_ILLEGAL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")


def _clean(v: object) -> object:
    if isinstance(v, str):
        return _ILLEGAL.sub("", v)
    return v


def parse_output(run_name: str, preview: bool = False, extraction: dict | None = None) -> pd.DataFrame:
    # preview=True reads the completed-shards-only aggregated_output_batch_results__preview.csv and writes
    # parsed_aggregated_batch_output__preview.csv;
    # chunks from not-yet-downloaded shards survive the left-join below with null flag columns (null model_y)
    definition = load_definition(extraction)
    definition.verify_run(run_name)
    row_processor = definition.row_processor()
    output_path = output_csv(run_name, preview=preview)
    if not os.path.exists(output_path):
        raise FileNotFoundError(f"Output CSV not found: {output_path} — run the download step first.")

    ref_df = pd.read_parquet(combined_ref(run_name))
    out_df = pd.read_csv(output_path, dtype={"custom_id": "string"})
    logger.info("Ref rows: %d, output rows: %d", len(ref_df), len(out_df))

    if definition.name == "source_aligned":
        if ref_df.chunk_ids.isna().any() or ref_df.chunk_ids.duplicated().any():
            raise ValueError("Reference chunk IDs must be unique and present")
        if out_df.custom_id.isna().any() or out_df.custom_id.duplicated().any():
            raise ValueError("Response IDs must be unique and present")
        if not out_df.custom_id.isin(ref_df.chunk_ids.astype(str)).all():
            raise ValueError("Response contains unknown chunk IDs")

    flat_df = pd.DataFrame([row_processor(row) for _, row in out_df.iterrows()], index=out_df.index)

    meta_cols = ["custom_id", "model", "prompt_tokens", "completion_tokens"]
    meta_df = out_df[[c for c in meta_cols if c in out_df.columns]].rename(
        columns={"custom_id": "chunk_ids", "model": "model_y"}
    )

    result = ref_df.merge(pd.concat([meta_df, flat_df], axis=1), on="chunk_ids", how="left")

    if definition.name == "source_aligned":
        result["validation_status"] = result.validation_status.fillna("missing")
        audit_path = parsed_csv(run_name, preview=preview).replace(".csv", "__validation.csv")
        result[["chunk_ids", "validation_status", "validation_error"]].to_csv(audit_path, index=False)

    result = result.apply(lambda col: col.map(_clean) if col.dtype == object else col)

    dest_path = parsed_csv(run_name, preview=preview)
    os.makedirs(os.path.dirname(dest_path) or ".", exist_ok=True)
    result.to_csv(dest_path, index=False)
    logger.info("Wrote %d rows → %s", len(result), dest_path)
    return result
