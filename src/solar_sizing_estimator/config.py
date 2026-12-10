"""Configuration via environment variables, with safe defaults.

All prices are *configurable planning defaults* in PKR, not live market
quotes. Override them in ``.env`` (see ``.env.example``) with current
local quotes before relying on any cost or payback number.
"""

from __future__ import annotations

import os
from dataclasses import dataclass


def _float_env(name: str, default: float) -> float:
    raw = os.getenv(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        return float(raw)
    except ValueError:
        return default


def _int_env(name: str, default: int) -> int:
    raw = os.getenv(name)
    if raw is None or raw.strip() == "":
        return default
    try:
        return int(raw)
    except ValueError:
        return default


@dataclass(frozen=True)
class Settings:
    random_seed: int = 42
    # Electricity price the household effectively pays, PKR per unit (kWh),
    # including taxes/surcharges as the user experiences them on the bill.
    default_tariff_pkr: float = 60.0
    # Value of exported surplus units (net metering), PKR per unit.
    # Deliberately below the import tariff: exported units are usually
    # credited at a lower rate. Set to 0 if there is no net metering.
    export_rate_pkr: float = 20.0
    panel_watt: int = 550
    panel_price_pkr: float = 28_000.0        # per panel, planning default
    inverter_price_per_kva_pkr: float = 22_000.0
    battery_price_per_kwh_pkr: float = 55_000.0  # usable-nameplate basis
    installation_fraction: float = 0.18      # structure, wiring, labour...
    # Overall system efficiency: inverter losses, temperature, dust,
    # wiring, mismatch. 0.75-0.82 is a typical planning range.
    system_efficiency: float = 0.78
    # Roof area per panel including spacing/access, sq ft.
    area_per_panel_sqft: float = 55.0
    days_per_month: float = 30.0
    # Grid emission factor used for CO2 avoided, kg CO2 per kWh.
    # Approximate planning value for a fossil-heavy grid mix.
    co2_kg_per_kwh: float = 0.45
    tariff_escalation_per_year: float = 0.05
    panel_degradation_per_year: float = 0.005
    maintenance_fraction_per_year: float = 0.01  # of upfront cost
    battery_depth_of_discharge: float = 0.80     # lithium-style usable share
    system_lifetime_years: int = 25


def get_settings() -> Settings:
    return Settings(
        random_seed=_int_env("RANDOM_SEED", 42),
        default_tariff_pkr=_float_env("DEFAULT_TARIFF_PKR", 60.0),
        export_rate_pkr=_float_env("EXPORT_RATE_PKR", 20.0),
        panel_watt=_int_env("PANEL_WATT", 550),
        panel_price_pkr=_float_env("PANEL_PRICE_PKR", 28_000.0),
        inverter_price_per_kva_pkr=_float_env("INVERTER_PRICE_PER_KVA_PKR", 22_000.0),
        battery_price_per_kwh_pkr=_float_env("BATTERY_PRICE_PER_KWH_PKR", 55_000.0),
        installation_fraction=_float_env("INSTALLATION_FRACTION", 0.18),
        system_efficiency=_float_env("SYSTEM_EFFICIENCY", 0.78),
        area_per_panel_sqft=_float_env("AREA_PER_PANEL_SQFT", 55.0),
        co2_kg_per_kwh=_float_env("CO2_KG_PER_KWH", 0.45),
        tariff_escalation_per_year=_float_env("TARIFF_ESCALATION_PER_YEAR", 0.05),
        panel_degradation_per_year=_float_env("PANEL_DEGRADATION_PER_YEAR", 0.005),
    )
