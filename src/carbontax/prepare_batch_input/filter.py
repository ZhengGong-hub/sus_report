"""Keyword filter over chunk DataFrames (columns `chunk_id`, `chunk`)."""
from __future__ import annotations

import logging
import re
from typing import Optional

import pandas as pd

logger = logging.getLogger(__name__)


class SemanticFilter:
    def __init__(self, keywords: Optional[list[str]] = None):
        self.keywords = keywords or ["carbon", "emission"]

    def filter(self, chunks_df: pd.DataFrame) -> pd.DataFrame:
        # keep only chunks containing at least one keyword (case-insensitive literal substring)
        if chunks_df is None or chunks_df.empty:
            return chunks_df

        pattern = "|".join(re.escape(k) for k in self.keywords)
        mask = chunks_df["chunk"].str.contains(pattern, case=False, na=False)
        filtered = chunks_df[mask].reset_index(drop=True)

        logger.info(
            "Keyword prefilter: %d → %d chunks (keywords: %s)",
            len(chunks_df), len(filtered), self.keywords,
        )
        return filtered
