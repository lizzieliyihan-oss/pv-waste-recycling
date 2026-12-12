"""Scenario-based PV module retirement, waste mass, and recycling potential model.

Implements:
1. State-level future capacity trend forecasting via scikit-learn Ridge polynomial regression
   (with an algebraically equivalent NumPy fallback if scikit-learn is not installed).
2. Cohort retirement calculation: retired_capacity(t) = added_capacity(t - L).
3. Waste mass estimation (metric tons) = retired_capacity_mw * mass_intensity.
4. Recycling potential breakdown (total, glass, aluminum, silicon, other).
5. Sensitivity analysis across mass intensity and collection/recycling rates.
"""

from typing import Tuple
import numpy as np
import pandas as pd

try:
    from sklearn.linear_model import Ridge
    from sklearn.metrics import r2_score
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import PolynomialFeatures

    HAS_SKLEARN = True
except ImportError:
    HAS_SKLEARN = False

from .config import (
    FORECAST_END_YEAR,
    MASS_INTENSITY_TONS_PER_MW,
    MATERIAL_FRACTIONS,
    PROJECTION_HORIZON_YEAR,
    RECYCLING_RATES,
    SCENARIOS,
)


def _fit_predict_ridge_poly(
    x_train: np.ndarray,
    y_train: np.ndarray,
    x_future: np.ndarray,
    degree: int = 2,
    alpha: float = 10.0,
) -> Tuple[np.ndarray, np.ndarray, float]:
    """Fit regularized polynomial regression using scikit-learn (or NumPy fallback)."""
    if HAS_SKLEARN:
        model = make_pipeline(PolynomialFeatures(degree=degree), Ridge(alpha=alpha))
        model.fit(x_train.reshape(-1, 1), y_train)
        y_pred_train = np.clip(model.predict(x_train.reshape(-1, 1)), 0.0, None)
        y_pred_future = (
            np.clip(model.predict(x_future.reshape(-1, 1)), 0.0, None)
            if len(x_future) > 0
            else np.array([])
        )
        r2 = float(r2_score(y_train, y_pred_train)) if np.std(y_train) > 1e-6 else np.nan
        return y_pred_train, y_pred_future, r2

    # Algebraically equivalent closed-form Ridge polynomial regression in NumPy
    X_tr = np.column_stack([x_train**p for p in range(degree + 1)])
    penalty = np.eye(degree + 1) * alpha
    penalty[0, 0] = 0.0  # Do not regularize intercept
    coef = np.linalg.solve(X_tr.T @ X_tr + penalty, X_tr.T @ y_train)
    y_pred_train = np.clip(X_tr @ coef, 0.0, None)

    if len(x_future) > 0:
        X_fu = np.column_stack([x_future**p for p in range(degree + 1)])
        y_pred_future = np.clip(X_fu @ coef, 0.0, None)
    else:
        y_pred_future = np.array([])

    ss_res = float(np.sum((y_train - y_pred_train) ** 2))
    ss_tot = float(np.sum((y_train - np.mean(y_train)) ** 2))
    r2 = 1.0 - ss_res / ss_tot if ss_tot > 1e-12 else np.nan
    return y_pred_train, y_pred_future, r2


def forecast_future_installations(
    hist_df: pd.DataFrame,
    end_year: int = FORECAST_END_YEAR,
    degree: int = 2,
    alpha: float = 10.0,
) -> Tuple[pd.DataFrame, pd.DataFrame]:
    """Forecast annual added solar capacity per state using regularized polynomial regression.

    Uses recent historical deployment (last 10 years when available) to fit a nonnegative
    trend model and reports per-state R^2 diagnostics.
    """
    last_hist_year = int(hist_df["year"].max())
    future_years = np.arange(last_hist_year + 1, end_year + 1)

    forecast_rows = []
    metric_rows = []

    for state, grp in hist_df.groupby("state"):
        grp = grp.sort_values("year")
        fit_grp = grp.tail(10)
        t0 = float(fit_grp["year"].min())
        x_train = fit_grp["year"].values.astype(float) - t0
        y_train = fit_grp["added_capacity_mw"].values.astype(float)
        x_future = future_years.astype(float) - t0

        _, y_future, r2 = _fit_predict_ridge_poly(
            x_train, y_train, x_future, degree=degree, alpha=alpha
        )

        metric_rows.append(
            {
                "state": state,
                "train_r2": round(r2, 4),
                "last_hist_mw": float(y_train[-1]),
            }
        )

        if len(future_years) > 0:
            cap_limit = max(float(grp["added_capacity_mw"].max()) * 3.0, 50.0)
            y_future = np.minimum(y_future, cap_limit)
            for yr, val in zip(future_years, y_future):
                forecast_rows.append(
                    {
                        "state": state,
                        "year": int(yr),
                        "added_capacity_mw": round(float(val), 2),
                        "is_forecast": True,
                    }
                )

    hist_tagged = hist_df[["state", "year", "added_capacity_mw"]].copy()
    hist_tagged["is_forecast"] = False

    combined = pd.concat([hist_tagged, pd.DataFrame(forecast_rows)], ignore_index=True)
    combined = combined.sort_values(["state", "year"]).reset_index(drop=True)
    combined["cumulative_capacity_mw"] = combined.groupby("state")["added_capacity_mw"].cumsum()

    return combined, pd.DataFrame(metric_rows)


def run_retirement_scenarios(
    capacity_df: pd.DataFrame,
    horizon_year: int = PROJECTION_HORIZON_YEAR,
    mass_intensity: float = MASS_INTENSITY_TONS_PER_MW["central"],
    recycling_rate: float = RECYCLING_RATES["central"],
) -> pd.DataFrame:
    """Compute annual & cumulative PV module waste and recyclable material mass per state.

    Retirement formula:
        retired_capacity(state, t) = added_capacity(state, t - L)
        estimated_waste_tons = retired_capacity_mw * mass_intensity
        recyclable_tons = estimated_waste_tons * material_fraction * recycling_rate
    """
    min_year = int(capacity_df["year"].min())
    all_years = np.arange(min_year, horizon_year + 1)

    results = []
    for scenario_key, cfg in SCENARIOS.items():
        L = cfg.lifetime_years

        for state, grp in capacity_df.groupby("state"):
            added_lookup = dict(zip(grp["year"], grp["added_capacity_mw"]))
            cum_waste = 0.0
            cum_recyclable = 0.0

            for yr in all_years:
                retired_mw = float(added_lookup.get(int(yr - L), 0.0))
                waste_tons = retired_mw * mass_intensity
                recyclable_total = waste_tons * sum(MATERIAL_FRACTIONS.values()) * recycling_rate
                glass_tons = waste_tons * MATERIAL_FRACTIONS["glass"] * recycling_rate
                al_tons = waste_tons * MATERIAL_FRACTIONS["aluminum"] * recycling_rate
                si_tons = waste_tons * MATERIAL_FRACTIONS["silicon"] * recycling_rate
                other_tons = waste_tons * MATERIAL_FRACTIONS["other_recoverable"] * recycling_rate

                cum_waste += waste_tons
                cum_recyclable += recyclable_total

                results.append(
                    {
                        "scenario_key": scenario_key,
                        "scenario_name": cfg.name,
                        "lifetime_years": L,
                        "state": state,
                        "year": int(yr),
                        "retired_capacity_mw": round(retired_mw, 3),
                        "annual_waste_tons": waste_tons,
                        "cumulative_waste_tons": cum_waste,
                        "recyclable_total_tons": recyclable_total,
                        "cumulative_recyclable_tons": cum_recyclable,
                        "glass_potential_tons": glass_tons,
                        "aluminum_potential_tons": al_tons,
                        "silicon_potential_tons": si_tons,
                        "other_potential_tons": other_tons,
                    }
                )

    return pd.DataFrame(results)


def run_sensitivity_analysis(
    capacity_df: pd.DataFrame,
    horizon_year: int = PROJECTION_HORIZON_YEAR,
) -> pd.DataFrame:
    """Evaluate low/central/high sensitivity bounds across mass intensity and recycling rates."""
    rows = []
    for mi_label, mi_val in MASS_INTENSITY_TONS_PER_MW.items():
        for rr_label, rr_val in RECYCLING_RATES.items():
            sim = run_retirement_scenarios(
                capacity_df,
                horizon_year=horizon_year,
                mass_intensity=mi_val,
                recycling_rate=rr_val,
            )
            for target_yr in (2030, 2040, horizon_year):
                sub = sim[sim["year"] == target_yr]
                nat = sub.groupby(["scenario_key", "scenario_name"], as_index=False)[
                    ["cumulative_waste_tons", "cumulative_recyclable_tons"]
                ].sum()
                for _, r in nat.iterrows():
                    rows.append(
                        {
                            "target_year": target_yr,
                            "scenario_key": r["scenario_key"],
                            "scenario_name": r["scenario_name"],
                            "mass_intensity_case": mi_label,
                            "mass_intensity_t_per_mw": mi_val,
                            "recycling_rate_case": rr_label,
                            "recycling_rate": rr_val,
                            "national_cumulative_waste_tons": round(
                                float(r["cumulative_waste_tons"]), 2
                            ),
                            "national_cumulative_recyclable_tons": round(
                                float(r["cumulative_recyclable_tons"]), 2
                            ),
                        }
                    )
    return pd.DataFrame(rows)


def build_state_priority_ranking(
    scenario_df: pd.DataFrame,
    scenario_key: str = "25y_central",
    target_year: int = PROJECTION_HORIZON_YEAR,
) -> pd.DataFrame:
    """Rank states by cumulative expected PV waste and material recycling potential."""
    sub = scenario_df[
        (scenario_df["scenario_key"] == scenario_key) & (scenario_df["year"] <= target_year)
    ]

    agg = sub.groupby("state", as_index=False).agg(
        cumulative_waste_tons=("annual_waste_tons", "sum"),
        cumulative_recyclable_tons=("recyclable_total_tons", "sum"),
        glass_tons=("glass_potential_tons", "sum"),
        aluminum_tons=("aluminum_potential_tons", "sum"),
        silicon_tons=("silicon_potential_tons", "sum"),
        other_tons=("other_potential_tons", "sum"),
    )

    total_us_waste = agg["cumulative_waste_tons"].sum()
    agg["us_waste_share_pct"] = (
        (agg["cumulative_waste_tons"] / total_us_waste * 100.0).round(2)
        if total_us_waste > 0
        else 0.0
    )
    agg = agg.sort_values("cumulative_waste_tons", ascending=False).reset_index(drop=True)
    agg.insert(0, "rank", np.arange(1, len(agg) + 1))
    return agg
