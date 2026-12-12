# Source inventory

The bundled **3_1_Generator_Y2025.xlsx** is the generator workbook from the [U.S. Energy Information Administration, Form EIA-860, 2025 annual data](https://www.eia.gov/electricity/data/eia860/). To replace a missing workbook, download the 2025 annual archive and extract that file into this directory. The Python program reads the workbook without editing it.

SHA-256 of the bundled workbook

~~~text
931e1ed0be2c6706794c196f158f779b5c8a32d08c61d748a823dfc25a3201a8
~~~

## Selection and reconciliation

- Read the second row as the header. Include the Operable sheet and RE records from Retired and Canceled.
- Keep valid state or DC codes, operating years 1995–2025 and nonnegative nameplate capacity. Require Technology to equal Solar Photovoltaic. Using SUN alone would add 13 thermal records totaling 1,406 MW.
- Check uniqueness by plant code and generator ID. The 7,999 operable records total 152,894.7 MW, consistent with [Electric Power Annual, Table 4.3](https://www.eia.gov/electricity/annual/table.php?t=epa_04_03.html). The 152 retired records add 89.8 MW to the historical cohorts.
- Matching operating years span 1998–2025. The 49 states plus DC yield 1,400 annual observations. North Dakota has no matching record and appears as N/A on the map.
- The 2025 inventory reconstructs additions by reported operating year. Older annual releases may differ. The inventory covers power plants with at least 1 MW of combined nameplate capacity and may omit previously retired equipment.

Inspect the generated [inventory audit](../processed/inventory_audit.csv), [excluded records](../processed/excluded_non_pv_solar.csv) and [installation cohorts](../processed/historical_cohorts.csv) for details.
