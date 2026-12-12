"""Model assumptions and scenario parameters for PV waste & recycling analysis.

All baseline parameters are documented for transparent sensitivity analysis.
"""

from dataclasses import dataclass
from typing import Dict, Tuple


@dataclass(frozen=True)
class ScenarioConfig:
    name: str
    lifetime_years: int
    description: str


# Three core retirement scenarios defined in the project proposal
SCENARIOS: Dict[str, ScenarioConfig] = {
    "25y_central": ScenarioConfig(
        name="25-Year Lifetime (Central)",
        lifetime_years=25,
        description="Central baseline case for typical c-Si PV module service life.",
    ),
    "30y_extended": ScenarioConfig(
        name="30-Year Lifetime (Extended)",
        lifetime_years=30,
        description="Longer service life or delayed retirement; lower and later waste.",
    ),
    "early_retirement": ScenarioConfig(
        name="Early Retirement (18-Year)",
        lifetime_years=18,
        description="Shorter effective life due to repowering, storm damage, or early failure.",
    ),
}

# Mass intensity assumptions (metric tons of PV module per MW nameplate capacity)
# Analyst-defined scenarios in metric tons per MW AC, not measured intensities.
MASS_INTENSITY_TONS_PER_MW: Dict[str, float] = {
    "low": 65.0,
    "central": 75.0,
    "high": 85.0,
}

# Illustrative silicon-module scenario, not a measured U.S. bill of materials.
# The composition sensitivity shifts 8 percentage points from aluminum to glass.
MATERIAL_FRACTIONS: Dict[str, float] = {
    "glass": 0.70,
    "aluminum": 0.18,
    "silicon": 0.035,
    "other_recoverable": 0.035,  # copper, silver, polymers/encapsulant
}

# Assumed collection & recycling rate scenarios (fraction of eligible mass recovered)
RECYCLING_RATES: Dict[str, float] = {
    "low": 0.30,
    "central": 0.60,
    "high": 0.85,
}

# Forecast horizon settings
FORECAST_END_YEAR: int = 2045
PROJECTION_HORIZON_YEAR: int = 2050

# Valid 50 US states + DC
US_STATES: Tuple[str, ...] = (
    "AL", "AK", "AZ", "AR", "CA", "CO", "CT", "DE", "DC", "FL",
    "GA", "HI", "ID", "IL", "IN", "IA", "KS", "KY", "LA", "ME",
    "MD", "MA", "MI", "MN", "MS", "MO", "MT", "NE", "NV", "NH",
    "NJ", "NM", "NY", "NC", "ND", "OH", "OK", "OR", "PA", "RI",
    "SC", "SD", "TN", "TX", "UT", "VT", "VA", "WA", "WV", "WI",
    "WY",
)
