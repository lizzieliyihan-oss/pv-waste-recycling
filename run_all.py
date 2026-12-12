"""Build the paper outputs from the bundled 2025 EIA workbook with python run_all.py."""
from src.evaluation import backtest, alternatives
import matplotlib
matplotlib.use("Agg")
import argparse
from pathlib import Path

from src.data_loader import generate_demo_dataset, load_eia860_excel, load_state_year_csv
from src.model import (
    build_state_priority_ranking,
    forecast_future_installations,
    run_retirement_scenarios,
    run_sensitivity_analysis,
)
from src.visualize import (
    plot_historical_and_forecast,
    plot_state_priority_ranking,
    plot_us_state_tile_map,
    plot_waste_scenarios_with_sensitivity,
)


def main():
    parser = argparse.ArgumentParser(description="U.S. State-Level PV Waste & Recycling Pipeline")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--input", type=Path, help="Path to EIA-860 .xlsx file or state-year .csv file.")
    group.add_argument("--demo", action="store_true", help="Run on synthetic demo data for pipeline testing.")
    args = parser.parse_args()

    root = Path(__file__).resolve().parent
    default_input = root / "data/raw/3_1_Generator_Y2025.xlsx"
    if args.demo:
        root = root / "demo"
    elif args.input is None:
        args.input = default_input
    elif args.input.resolve() != default_input.resolve():
        root = root / "custom"
    proc_dir = root / "data" / "processed"
    fig_dir = root / "figures"
    proc_dir.mkdir(parents=True, exist_ok=True)
    fig_dir.mkdir(parents=True, exist_ok=True)

    # 1. Load & clean historical capacity data
    if args.demo:
        print("[1/5] Generating synthetic DEMO dataset (for pipeline testing only)...")
        hist_df = generate_demo_dataset()
    else:
        print(f"[1/5] Loading input dataset: {args.input}")
        if args.input.suffix.lower() == ".xlsx":
            hist_df = load_eia860_excel(args.input, proc_dir)
        else:
            hist_df = load_state_year_csv(args.input)

    hist_df.to_csv(proc_dir / "cleaned_state_year_capacity.csv", index=False)
    print(f"      Cleaned panel: {len(hist_df):,} rows across {hist_df['state'].nunique()} jurisdictions.")

    # 2. Forecast future solar installations
    print("[2/5] Fitting state-level scikit-learn trend forecasts...")
    full_cap_df, fit_metrics = forecast_future_installations(hist_df)
    full_cap_df.to_csv(proc_dir / "capacity_historical_and_forecast.csv", index=False)
    fit_metrics.to_csv(proc_dir / "forecast_model_metrics.csv", index=False)

    validation = backtest(hist_df, proc_dir)

    # 3. Run 3 retirement scenarios (25y central, 30y extended, 18y early)
    print("[3/5] Computing waste & recycling potential across 3 lifetime scenarios...")
    scenario_df = run_retirement_scenarios(full_cap_df)
    scenario_df.to_csv(proc_dir / "state_waste_scenarios.csv", index=False)

    nat_summary = scenario_df.groupby(["scenario_key", "scenario_name", "year"], as_index=False)[
        ["annual_waste_tons", "cumulative_waste_tons", "recyclable_total_tons", "cumulative_recyclable_tons"]
    ].sum()
    nat_summary.to_csv(proc_dir / "national_waste_scenarios.csv", index=False)

    # 4. Sensitivity analysis & state priority ranking
    print("[4/5] Running sensitivity analysis and state priority ranking...")
    sens_df = run_sensitivity_analysis(full_cap_df)
    sens_df.to_csv(proc_dir / "sensitivity_summary.csv", index=False)

    ranking_df = build_state_priority_ranking(scenario_df, scenario_key="25y_central", target_year=2050)
    ranking_df.to_csv(proc_dir / "state_priority_ranking_2050.csv", index=False)

    alternatives(full_cap_df, ranking_df, proc_dir)

    # 5. Generate publication-ready figures
    print("[5/5] Generating IEEE-ready figures (360 DPI)...")
    f1 = plot_historical_and_forecast(full_cap_df, fig_dir, validation)
    f2 = plot_waste_scenarios_with_sensitivity(scenario_df, sens_df, fig_dir)
    f3 = plot_state_priority_ranking(ranking_df, fig_dir, top_n=10)
    f4 = plot_us_state_tile_map(ranking_df, fig_dir)

    # Print headline metrics for quick verification
    print("\n=== Headline Results (2050, 25-Year Central Case) ===")
    top5 = ranking_df.head(5)
    total_2050 = ranking_df["cumulative_waste_tons"].sum()
    print(f"National Cumulative PV Waste by 2050: {total_2050 / 1e6:.2f} million metric tons")
    print(f"Top 5 States Share of National Waste: {100 * top5['cumulative_waste_tons'].sum() / total_2050:.2f}%")
    print(top5[["rank", "state", "cumulative_waste_tons", "us_waste_share_pct"]].to_string(index=False))
    print(f"\nSaved figures: {[f.name for f in (f1, f2, f3, f4)]}")


if __name__ == "__main__":
    main()
