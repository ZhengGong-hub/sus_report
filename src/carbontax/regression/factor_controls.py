"""Prior-December factor controls, resolved to one observation per firm/year/factor."""
from __future__ import annotations

import logging

import numpy as np
import pandas as pd

logger = logging.getLogger(__name__)
CELL = ["companyid", "year"]


class FactorControls:
    def __init__(self, config: dict):
        self.config = dict(config)
        self.tolerance_days = config["tolerance_days"]
        if isinstance(self.tolerance_days, bool) or not isinstance(self.tolerance_days, int) or self.tolerance_days < 0:
            raise ValueError("factor_controls.tolerance_days must be a nonnegative integer")
        offsets = {"previous_calendar_year_end": 1, "two_years_prior_calendar_year_end": 2}
        if config["cutoff"] not in offsets:
            raise ValueError(f"factor_controls.cutoff must be one of {list(offsets)}")
        self.year_offset = offsets[config["cutoff"]]
        if config["duplicate_fallback"] != "first_source_row":
            raise ValueError("factor_controls.duplicate_fallback must be first_source_row")
        self.preferred_iid = str(config["preferred_iid"]).zfill(2)
        names = config["names"]
        if not isinstance(names, list) or not names or len(set(names)) != len(names):
            raise ValueError("factor_controls.names must be a nonempty list of unique factor names")
        lookup = pd.read_csv(config["lookup_csv"])
        for col in ["factorid", "factorname", "column_name"]:
            if lookup[col].isna().any() or lookup[col].duplicated().any():
                raise ValueError(f"Factor lookup must have unique nonmissing {col}")
        if not lookup.column_name.str.fullmatch(r"control_[a-z0-9_]+").all():
            raise ValueError("Factor column names must be formula-safe control_* identifiers")
        missing = set(names) - set(lookup.factorname)
        if missing:
            raise ValueError(f"Unknown factor names: {sorted(missing)}")
        self.lookup = lookup.set_index("factorname").loc[names].reset_index()
        self.columns = self.lookup.column_name.tolist()
        self.indicators = [c + "__imputed" for c in self.columns]
        self.labels = dict(zip(self.columns, self.lookup.factorname))
        self.labels.update({c + "__imputed": name + " (missing indicator)"
                            for c, name in zip(self.columns, self.lookup.factorname)})

    @staticmethod
    def fill_annual_mean(annual: pd.DataFrame, col: str) -> None:
        """Equal-weight company means, after as-of matching, before window expansion."""
        observed = annual[col].copy()
        means = observed.groupby(annual.factor_cutoff_date).transform("mean")
        annual[col + "__observed"] = observed
        annual[col + "__imputed"] = observed.isna().astype(float)
        annual[col + "__cutoff_mean"] = means
        annual[col] = observed.fillna(means)
        if annual[col].isna().any():
            years = sorted(annual.loc[annual[col].isna(), "year"].unique().tolist())
            logger.warning("%s: no same-cutoff donors for years %s; leaving missing (no future-year fallback)",
                           col, years)

    def annual(self, cells: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
        """Return unique annual values with provenance, plus per-factor coverage."""
        raw = pd.read_csv(self.config["source_csv"], encoding="utf-8-sig",
                          usecols=["COMPANYID", "ASOFDATE", "IID", "FACTORID", "FACTORNAME", "FACTORVALUE"],
                          dtype={"COMPANYID": "string", "IID": "string"})
        raw = raw[raw.FACTORID.isin(self.lookup.factorid)].copy()
        expected = raw.FACTORID.map(self.lookup.set_index("factorid").factorname)
        if not raw.FACTORNAME.eq(expected).all():
            raise ValueError("Source factor ID/name pairs disagree with control_factor_lookup.csv")
        raw = raw.rename(columns={"COMPANYID": "companyid", "ASOFDATE": "source_date"})
        raw["source_date"] = pd.to_datetime(raw.source_date, errors="raise").dt.normalize()
        raw["companyid"] = raw.companyid.str.strip()
        if raw[["companyid", "source_date"]].isna().any().any() or raw.companyid.eq("").any():
            raise ValueError("Factor source has missing company IDs or dates")
        raw["IID"] = raw.IID.str.strip().str.zfill(2)
        raw["FACTORVALUE"] = pd.to_numeric(raw.FACTORVALUE, errors="raise")
        raw["FACTORVALUE"] = raw.FACTORVALUE.where(np.isfinite(raw.FACTORVALUE))
        raw["preferred"] = raw.IID.eq(self.preferred_iid).fillna(False)
        before = len(raw)
        # Stable ordering keeps the first original CSV row within each priority class.
        # Choose the IID before dropping missing values; an IID 01 missing value does
        # not authorize taking a different security's value at the same date.
        raw = raw.sort_values("preferred", ascending=False, kind="stable").drop_duplicates(
            ["companyid", "source_date", "FACTORID"], keep="first")
        logger.info("Factor source: resolved %d duplicate company/date/factor rows", before-len(raw))
        annual = cells[CELL].drop_duplicates().copy()
        annual["companyid"] = annual.companyid.astype("string")
        annual["factor_cutoff_date"] = pd.to_datetime(
            (annual.year.astype(int)-self.year_offset).astype(str)+"-12-31")
        annual = annual.sort_values("factor_cutoff_date", kind="stable").reset_index(drop=True)
        coverage = []
        for factor in self.lookup.itertuples(index=False):
            col = factor.column_name
            source = raw[(raw.FACTORID == factor.factorid) & raw.FACTORVALUE.notna()].copy()
            source = source[["companyid", "source_date", "FACTORVALUE", "IID"]].sort_values("source_date")
            joined = pd.merge_asof(annual[CELL+["factor_cutoff_date"]], source,
                                   left_on="factor_cutoff_date", right_on="source_date", by="companyid",
                                   direction="backward", allow_exact_matches=True,
                                   tolerance=pd.Timedelta(days=self.tolerance_days))
            age = (joined.factor_cutoff_date-joined.source_date).dt.days
            assert len(joined) == len(annual)
            assert age.dropna().between(0, self.tolerance_days).all()
            annual[col] = joined.FACTORVALUE
            annual[col+"__source_date"] = joined.source_date
            annual[col+"__age_days"] = age
            annual[col+"__iid"] = joined.IID
            self.fill_annual_mean(annual, col)
            coverage.append({"factorname": factor.factorname, "column_name": col,
                             "company_years": len(annual), "matched": int(age.notna().sum()),
                             "missing": int(age.isna().sum()), "carried_forward": int(age.gt(0).sum()),
                             "max_age_days": age.max(),
                             "mean_imputed": int((age.isna() & annual[col].notna()).sum()),
                             "missing_after_imputation": int(annual[col].isna().sum())})
        assert not annual.duplicated(CELL).any()
        return annual.sort_values(CELL).reset_index(drop=True), pd.DataFrame(coverage)

    def attach(self, panel: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
        annual, coverage = self.annual(panel[CELL])
        if set(annual.columns[2:]) & set(panel.columns):
            raise ValueError("Factor controls already present in panel; avoid attaching twice")
        panel = panel.copy()
        panel["companyid"] = panel.companyid.astype("string")
        merged = panel.merge(annual, on=CELL, how="left", validate="many_to_one", sort=False)
        assert len(merged) == len(panel)
        return merged, annual, coverage
