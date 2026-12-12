"""Prepare annual cohorts from an EIA-860 generator workbook or a state-year CSV."""
from pathlib import Path
import numpy as np
import pandas as pd
from .config import US_STATES


def load_eia860_excel(filepath: Path, audit_dir: Path) -> pd.DataFrame:
    """Read the two generator sheets in the 2025 annual workbook. Keep PV only."""
    fields = ["State", "Technology", "Prime Mover", "Status", "Operating Year",
              "Energy Source 1", "Nameplate Capacity (MW)", "Retirement Year",
              "Plant Name", "Plant Code", "Generator ID"]
    sheets = pd.read_excel(filepath, sheet_name=["Operable", "Retired and Canceled"],
                           header=1, usecols=lambda c: c.strip() in fields)
    frames = []
    for sheet, data in sheets.items():
        data.columns = data.columns.str.strip()
        data["source_sheet"] = sheet
        data["excel_row"] = data.index + 3
        if sheet == "Retired and Canceled":
            data = data[data["Status"].str.strip().eq("RE")]
        frames.append(data)
    raw = pd.concat(frames, ignore_index=True).rename(columns={
        "State": "state", "Operating Year": "year", "Nameplate Capacity (MW)": "added_capacity_mw"})
    raw["year"] = pd.to_numeric(raw.year, errors="coerce")
    raw["state"] = raw.state.str.strip().str.upper()
    raw = raw[raw.state.isin(US_STATES) & raw.year.between(1995, 2025)
              & raw.added_capacity_mw.ge(0)].copy()
    # SUN also identifies concentrating solar thermal units.
    is_pv = raw["Technology"].str.strip().eq("Solar Photovoltaic")
    raw[~is_pv & raw["Energy Source 1"].eq("SUN")].to_csv(
        audit_dir / "excluded_non_pv_solar.csv", index=False)
    pv = raw[is_pv].copy()
    if pv.duplicated(["Plant Code", "Generator ID"]).any():
        raise ValueError("Duplicate plant and generator IDs. Review the workbook.")
    pv.groupby(["source_sheet", "Status"], as_index=False).agg(
        units=("year","size"), capacity_mw=("added_capacity_mw","sum")
    ).to_csv(audit_dir / "inventory_audit.csv", index=False)
    pv.groupby("year", as_index=False).agg(
        units=("state","size"), capacity_mw=("added_capacity_mw","sum")
    ).to_csv(audit_dir / "historical_cohorts.csv", index=False)
    return clean_state_year_capacity(pv[["state", "year", "added_capacity_mw"]])


def load_state_year_csv(filepath: Path) -> pd.DataFrame:
    """Load a pre-cleaned or custom CSV containing state, year, and added_capacity_mw."""
    df = pd.read_csv(filepath)
    df.columns = [str(c).strip().lower() for c in df.columns]

    rename_map = {}
    for col in df.columns:
        if col in ("state", "state_code", "st"):
            rename_map[col] = "state"
        elif col in ("year", "operating_year", "install_year"):
            rename_map[col] = "year"
        elif col in ("added_capacity_mw", "capacity_mw", "nameplate_capacity_mw", "mw"):
            rename_map[col] = "added_capacity_mw"

    df = df.rename(columns=rename_map)
    required = {"state", "year", "added_capacity_mw"}
    if not required.issubset(df.columns):
        raise ValueError(f"CSV must contain columns {required}; found {set(df.columns)}")

    return clean_state_year_capacity(df[["state", "year", "added_capacity_mw"]])


def clean_state_year_capacity(df: pd.DataFrame) -> pd.DataFrame:
    """Standardize state codes, coerce numeric types, and aggregate by state and year."""
    out = df.copy()
    out["state"] = out["state"].astype(str).str.strip().str.upper()
    out = out[out["state"].isin(US_STATES)]

    out["year"] = pd.to_numeric(out["year"], errors="coerce")
    out["added_capacity_mw"] = pd.to_numeric(out["added_capacity_mw"], errors="coerce")
    out = out.dropna(subset=["year", "added_capacity_mw"])

    out["year"] = out["year"].astype(int)
    out = out[(out["year"] >= 1995) & (out["year"] <= 2025)]
    out = out[out["added_capacity_mw"] >= 0]

    if out.empty:
        raise ValueError("No eligible records in 1995–2025.")
    grouped = (
        out.groupby(["state", "year"], as_index=False)["added_capacity_mw"]
        .sum()
        .sort_values(["state", "year"])
        .reset_index(drop=True)
    )

    # Reindex to a complete state x year panel with 0 MW for years with no additions
    min_year = int(grouped["year"].min())
    max_year = int(grouped["year"].max())
    full_index = pd.MultiIndex.from_product(
        [sorted(grouped["state"].unique()), range(min_year, max_year + 1)],
        names=["state", "year"],
    )
    panel = (
        grouped.set_index(["state", "year"])
        .reindex(full_index, fill_value=0.0)
        .reset_index()
    )
    panel["cumulative_capacity_mw"] = panel.groupby("state")["added_capacity_mw"].cumsum()
    return panel


def generate_demo_dataset(seed: int = 507) -> pd.DataFrame:
    """Generate a synthetic US state-year PV deployment dataset for pipeline testing ONLY.

    WARNING: Replace with real EIA Form 860 / NREL data before generating final report numbers.
    """
    rng = np.random.default_rng(seed)
    years = np.arange(2005, 2025)

    # Relative deployment weights reflecting realistic US state solar concentration
    major_weights = {
        "CA": 28.0, "TX": 24.0, "FL": 12.0, "NC": 8.5, "AZ": 7.5,
        "NV": 6.0, "GA": 5.5, "VA": 5.0, "NY": 4.8, "NJ": 4.5,
        "MA": 4.2, "CO": 3.8, "OH": 3.5, "IN": 3.4, "UT": 3.2,
        "SC": 2.8, "MN": 2.5, "IL": 2.4, "MD": 2.2, "PA": 2.0,
    }

    rows = []
    for st in US_STATES:
        base_weight = major_weights.get(st, rng.uniform(0.15, 1.5))
        # Exponential S-curve growth with realistic state-level noise
        for yr in years:
            t = yr - 2005
            growth = (t / 19.0) ** 2.6
            # Texas & Florida accelerated later than California
            if st in ("TX", "FL", "VA", "OH", "IN") and yr < 2016:
                growth *= 0.25
            added = max(0.0, base_weight * 120.0 * growth * rng.uniform(0.75, 1.25))
            rows.append({"state": st, "year": int(yr), "added_capacity_mw": round(added, 2)})

    return clean_state_year_capacity(pd.DataFrame(rows))


