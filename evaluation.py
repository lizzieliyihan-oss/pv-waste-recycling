"""Chronological evaluation and alternative deployment scenario."""
import numpy as np
import pandas as pd
from datasets import Dataset, disable_progress_bars
from .model import forecast_future_installations, run_retirement_scenarios


def backtest(hist, output):
    """Partition by time with Hugging Face Datasets, with no download or upload."""
    disable_progress_bars()
    panel = Dataset.from_pandas(hist[["state", "year", "added_capacity_mw"]], preserve_index=False)
    cutoff = int(hist.year.max()) - 3
    train = panel.filter(lambda year: year <= cutoff, input_columns="year").to_pandas()
    hold = panel.filter(lambda year: year > cutoff, input_columns="year").to_pandas()
    if train.year.nunique() < 10:
        raise ValueError("At least 13 years are required for this holdout design.")
    forecast, _ = forecast_future_installations(train, cutoff + 3)
    preds = forecast.loc[forecast.is_forecast, ["state", "year", "added_capacity_mw"]]
    last = train[train.year == cutoff].set_index("state").added_capacity_mw
    compare = hold.rename(columns={"added_capacity_mw":"observed_mw"}).merge(
        preds.rename(columns={"added_capacity_mw":"ridge_mw"}), on=["state","year"], validate="1:1")
    compare["persistence_mw"] = compare.state.map(last)
    compare.to_csv(output / "backtest_regions.csv", index=False)
    annual = compare.groupby("year", as_index=False).sum(numeric_only=True)
    annual.to_csv(output / "backtest_national.csv", index=False)
    metrics = []
    for col in ["ridge_mw", "persistence_mw"]:
        err = compare[col] - compare.observed_mw
        metrics.append(dict(model=col, holdout_start=cutoff+1, holdout_end=cutoff+3,
                            n=len(err), mae_mw=err.abs().mean(), rmse_mw=np.sqrt((err**2).mean())))
    pd.DataFrame(metrics).to_csv(output / "backtest_metrics.csv", index=False)
    return annual


def alternatives(full, ranking, output):
    latest = full[~full.is_forecast].sort_values("year").groupby("state").tail(1)
    flat = full.copy()
    mask = flat.is_forecast
    flat.loc[mask,"added_capacity_mw"] = flat.loc[mask,"state"].map(
        latest.set_index("state").added_capacity_mw)
    rows = []
    for name, cap in [("ridge",full),("repeat_last_year",flat)]:
        sim = run_retirement_scenarios(cap)
        for key, grp in sim[sim.year == 2050].groupby("scenario_key"):
            rows.append(dict(deployment=name, scenario=key, waste_tons=grp.cumulative_waste_tons.sum()))
    pd.DataFrame(rows).to_csv(output / "deployment_sensitivity.csv",index=False)
    from .config import RECYCLING_RATES, MATERIAL_FRACTIONS
    mass = ranking.cumulative_waste_tons.sum() * RECYCLING_RATES["central"]
    comp = []
    for name, fractions in [("base",MATERIAL_FRACTIONS),
                            ("lower_aluminum",dict(MATERIAL_FRACTIONS, glass=.78, aluminum=.10))]:
        for material, fraction in fractions.items():
            comp.append(dict(case=name, material=material, fraction=fraction,
                             recovered_tons=mass*fraction))
    pd.DataFrame(comp).to_csv(output / "composition_sensitivity.csv",index=False)
