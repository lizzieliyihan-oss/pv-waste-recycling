# Retirement and Recycling of U.S. Utility-Scale Photovoltaic Modules through 2050

Yihan Li · University of Michigan · DATASCI 507

[Read the four-page report](main.pdf) · [Results workbook](processed%20data.xlsx) · [References](references.bib)

When might retired solar panels reach recyclers, and which states could supply the largest volumes? This Python analysis groups U.S. utility-scale PV generators by state and operating year, estimates annual additions, and translates installation cohorts into retirement and material recovery scenarios.

## Reproduce the report data

Keep the Python files and the [original EIA workbook](3_1_Generator_Y2025.xlsx) together in the project folder. Use Python 3.12. Extract the project first and open a terminal in the folder containing `run_all.py`. The first installation needs internet access. The analysis uses local files and requires no Hugging Face credentials.

### Windows PowerShell

~~~powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe run_all.py
~~~

### macOS or Linux

~~~bash
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
.venv/bin/python run_all.py
~~~

Once the environment exists, repeat the last command to regenerate the CSV tables and PNG figures. The packaged run used Python 3.12, pandas 2.2.3, NumPy 2.3.5, scikit-learn 1.8.0, Matplotlib 3.10.8, openpyxl 3.1.5, datasets 3.6.0 and PyArrow 19.0.1.

## Results through 2050

Cumulative national totals through 2050 are in million metric tons. The conversion uses an illustrative 75 metric tons per MW AC and recovers 60% of the eligible 95% of module mass.

| Assumed life | Waste | Potential recovery | Last installation year included |
| --- | ---: | ---: | ---: |
| 18 years | 45.476 | 25.922 | 2032 |
| 25 years | 11.474 | 6.540 | 2025 |
| 30 years | 3.546 | 2.021 | 2020 |

For the 25-year case, 152,984.5 MW × 75 t/MW gives 11,473,837.5 metric tons. Texas, California, Florida, North Carolina and Arizona account for 52.75% of this mass. Annual waste in 2050 alone is 2,223,345 tons.

## How it works

1. [Load and clean](data_loader.py) the 2025 EIA-860 workbook. Keep photovoltaic technology, group by state and operating year, and fill missing years with zero within represented jurisdictions.
2. [Evaluate the forecast](evaluation.py) using Hugging Face Datasets to split the local panel chronologically. Fit 2013–2022, predict 2023–2025 and compare with repeating 2022. Mean absolute error is 296.17 MW for ridge and 346.64 MW for persistence across 150 jurisdiction-years. The model underestimates national additions in all three years.
3. [Fit and simulate](model.py) each jurisdiction with a quadratic ridge trend over 2016–2025. Projections have a floor of zero and a ceiling equal to the larger of 50 MW and three times the historical peak annual addition. Apply the [lifetime, mass and recovery assumptions](config.py) and aggregate annual and cumulative results.
4. [Draw four figures](visualize.py) from the model outputs. The program creates a `figures/` folder for new plots and a `data/processed/` folder for 15 CSV tables. The Excel workbook combines the original 15 results and includes an index. Rerunning the script leaves the submitted workbook and plots intact.

| Question | Main output files in data/processed |
| --- | --- |
| Which generators were retained or excluded? | inventory_audit.csv, excluded_non_pv_solar.csv, historical_cohorts.csv |
| How did deployment change? | cleaned_state_year_capacity.csv, capacity_historical_and_forecast.csv, forecast_model_metrics.csv |
| How accurate were predictions on held-out years? | backtest_regions.csv, backtest_national.csv, backtest_metrics.csv |
| How much waste and recoverable material? | national_waste_scenarios.csv, state_waste_scenarios.csv, state_priority_ranking_2050.csv |
| How sensitive are estimates to assumptions? | sensitivity_summary.csv, deployment_sensitivity.csv, composition_sensitivity.csv |

Capacity columns use MW. Mass columns use metric tons. The cumulative capacity series adds each installation once and does not subtract retirements. Columns beginning with cumulative sum flows through the indicated year. The training R² in forecast_model_metrics.csv describes in-sample fit only.

## Interpretation and limits

For the 18-year case, holding future additions at 2025 levels lowers cumulative waste to 27.037 million metric tons. The 25- and 30-year cases need no future additions through 2050. Fixed lifetimes replace actual retirement dates even for retired generators. The recovery calculation assumes a common composition and process yield. The alternative mix lowers aluminum from 18% to 10% and raises glass from 70% to 78%. Site selection would also require transport, cost and existing capacity data.

## Source inventory

The bundled **3_1_Generator_Y2025.xlsx** is the generator workbook from the [U.S. Energy Information Administration, Form EIA-860, 2025 annual data](https://www.eia.gov/electricity/data/eia860/). To replace a missing workbook, download the 2025 annual archive and extract that file into this directory. The Python program reads the workbook without editing it.

SHA-256 of the bundled workbook

~~~text
931e1ed0be2c6706794c196f158f779b5c8a32d08c61d748a823dfc25a3201a8
~~~

### Selection and reconciliation

- Read the second row as the header. Include the Operable sheet and RE records from Retired and Canceled.
- Keep valid state or DC codes, operating years 1995–2025 and nonnegative nameplate capacity. Require Technology to equal Solar Photovoltaic. Using SUN alone would add 13 thermal records totaling 1,406 MW.
- Check uniqueness by plant code and generator ID. The 7,999 operable records total 152,894.7 MW, consistent with [Electric Power Annual, Table 4.3](https://www.eia.gov/electricity/annual/table.php?t=epa_04_03.html). The 152 retired records add 89.8 MW to the historical cohorts.
- Matching operating years span 1998–2025. The 49 states plus DC yield 1,400 annual observations. North Dakota has no matching record and appears as N/A on the map.
- The 2025 inventory reconstructs additions by reported operating year. Older annual releases may differ. The inventory covers power plants with at least 1 MW of combined nameplate capacity and may omit previously retired equipment.

## Other inputs and report compilation

Append `--demo` to the run command for synthetic data written under demo/. Append `--input path/to/file.csv` for a custom panel with columns state, year and added_capacity_mw, or provide a compatible EIA workbook. Use two-letter U.S. codes and at least 13 consecutive years ending in 2025 for comparable plots. Nondefault inputs write under custom/. Each run replaces outputs in its own location.

To rebuild the PDF, use a TeX installation with IEEEtran and BibTeX. The numerical tables and prose in main.tex describe the bundled run. Update them manually if changing the data or assumptions.

~~~bash
pdflatex main.tex
bibtex main
pdflatex main.tex
pdflatex main.tex
~~~

For Overleaf, put main.tex, references.bib and the four PNG files at the top level of one ZIP and upload it as a new project. Choose pdfLaTeX and main.tex.
