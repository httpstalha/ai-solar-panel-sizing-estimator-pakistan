"""Core solar sizing calculations (pure Python, standard library only).

Everything here is a transparent planning model:

- Monthly generation  = panels x panel watts x peak-sun-hours x days
  x system efficiency / 1000  (kWh).
- Monthly saving      = self-consumed units x tariff
  + exported surplus units x export rate.
- Payback             = upfront cost / (annual saving - maintenance).
- 25-year saving      = sum over years of saving escalated by tariff
  growth, reduced by panel degradation, minus maintenance and the
  upfront cost.

Prices come from :class:`~solar_sizing_estimator.config.Settings` and
are configurable defaults, not live market quotes.
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field

from .config import Settings, get_settings
from .data import get_appliance, get_city

# Discrete equipment sizes commonly sold in Pakistan (planning options).
INVERTER_OPTIONS_KVA: tuple[float, ...] = (1.5, 2.0, 3.0, 3.6, 5.0, 6.0, 8.0, 10.0, 15.0, 20.0)
BATTERY_OPTIONS_KWH: tuple[float, ...] = (2.5, 5.0, 7.5, 10.0, 15.0, 20.0, 30.0)
MAX_PANELS = 120


def _require_positive(name: str, value: float) -> float:
    if value is None or not isinstance(value, (int, float)) or isinstance(value, bool):
        raise ValueError(f"{name} must be a number")
    if not math.isfinite(value) or value <= 0:
        raise ValueError(f"{name} must be positive")
    return float(value)


def _require_non_negative(name: str, value: float) -> float:
    if value is None or not isinstance(value, (int, float)) or isinstance(value, bool):
        raise ValueError(f"{name} must be a number")
    if not math.isfinite(value) or value < 0:
        raise ValueError(f"{name} must be zero or positive")
    return float(value)


# ---------------------------------------------------------------- load

@dataclass
class LoadSummary:
    monthly_units_kwh: float
    daily_units_kwh: float
    peak_load_kw: float
    items: list[dict] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "monthly_units_kwh": round(self.monthly_units_kwh, 1),
            "daily_units_kwh": round(self.daily_units_kwh, 2),
            "peak_load_kw": round(self.peak_load_kw, 2),
            "items": self.items,
        }


def appliance_load(items: list[dict], settings: Settings | None = None) -> LoadSummary:
    """Monthly units + peak load from an appliance list.

    Each item: ``{"appliance": "ceiling_fan", "quantity": 4,
    "watts": optional override, "hours_per_day": optional override}``.
    A free-form ``{"name": ..., "watts": ..., "quantity": ...,
    "hours_per_day": ...}`` item is also accepted.
    """
    settings = settings or get_settings()
    if not items:
        raise ValueError("appliance list is empty")
    total_daily_kwh = 0.0
    peak_watts = 0.0
    detail: list[dict] = []
    for item in items:
        if not isinstance(item, dict):
            raise ValueError("each appliance item must be an object")
        key = item.get("appliance") or item.get("key")
        name = item.get("name")
        watts = item.get("watts")
        hours = item.get("hours_per_day")
        if key:
            appliance = get_appliance(str(key))
            name = name or appliance.name
            watts = appliance.watts if watts is None else watts
            hours = appliance.typical_hours_per_day if hours is None else hours
        if not name:
            raise ValueError("each appliance item needs 'appliance' or 'name' + 'watts'")
        watts = _require_positive(f"watts for {name}", watts)
        hours = _require_non_negative(f"hours_per_day for {name}", 8.0 if hours is None else hours)
        if hours > 24:
            raise ValueError(f"hours_per_day for {name} cannot exceed 24")
        quantity = item.get("quantity", 1)
        if not isinstance(quantity, int) or isinstance(quantity, bool) or quantity <= 0:
            raise ValueError(f"quantity for {name} must be a positive whole number")
        daily_kwh = watts * quantity * hours / 1000.0
        total_daily_kwh += daily_kwh
        peak_watts += watts * quantity
        detail.append({
            "name": name,
            "quantity": quantity,
            "watts_each": watts,
            "hours_per_day": hours,
            "daily_kwh": round(daily_kwh, 3),
            "monthly_kwh": round(daily_kwh * settings.days_per_month, 1),
        })
    if total_daily_kwh <= 0:
        raise ValueError("appliance list produces zero load; check hours_per_day")
    return LoadSummary(
        monthly_units_kwh=total_daily_kwh * settings.days_per_month,
        daily_units_kwh=total_daily_kwh,
        peak_load_kw=peak_watts / 1000.0,
        items=detail,
    )


def estimate_peak_load_kw(monthly_units_kwh: float) -> float:
    """Rough peak load when only monthly units are known.

    Average load = units / 720 h; household peak is typically about
    3x the average. This is a planning heuristic, clearly labelled.
    """
    units = _require_positive("monthly_units_kwh", monthly_units_kwh)
    return max(0.5, units / 720.0 * 3.0)


# ------------------------------------------------------------ generation

def monthly_generation_kwh(
    panel_count: int,
    peak_sun_hours: float,
    panel_watt: int | None = None,
    settings: Settings | None = None,
) -> float:
    settings = settings or get_settings()
    if not isinstance(panel_count, int) or isinstance(panel_count, bool) or panel_count < 0:
        raise ValueError("panel_count must be a non-negative whole number")
    psh = _require_positive("peak_sun_hours", peak_sun_hours)
    watts = panel_watt or settings.panel_watt
    _require_positive("panel_watt", watts)
    return panel_count * watts * psh * settings.days_per_month * settings.system_efficiency / 1000.0


def required_panels(
    target_monthly_kwh: float,
    peak_sun_hours: float,
    panel_watt: int | None = None,
    settings: Settings | None = None,
) -> int:
    """Panels needed to generate at least ``target_monthly_kwh``/month."""
    target = _require_positive("target_monthly_kwh", target_monthly_kwh)
    per_panel = monthly_generation_kwh(1, peak_sun_hours, panel_watt, settings)
    return max(1, math.ceil(target / per_panel))


def max_panels_for_roof(roof_area_sqft: float, settings: Settings | None = None) -> int:
    settings = settings or get_settings()
    roof = _require_positive("roof_area_sqft", roof_area_sqft)
    return int(roof // settings.area_per_panel_sqft)


def roof_area_needed_sqft(panel_count: int, settings: Settings | None = None) -> float:
    settings = settings or get_settings()
    return panel_count * settings.area_per_panel_sqft


# -------------------------------------------------------------- equipment

def choose_inverter_kva(panel_kwp: float, peak_load_kw: float | None = None) -> float:
    """Smallest standard inverter covering panels and peak load.

    The inverter should handle at least ~90% of panel DC capacity and
    the household peak load with 25% headroom for motor starting.
    """
    _require_positive("panel_kwp", panel_kwp)
    needed = panel_kwp * 0.9
    if peak_load_kw:
        needed = max(needed, _require_positive("peak_load_kw", peak_load_kw) * 1.25)
    for option in INVERTER_OPTIONS_KVA:
        if option >= needed:
            return option
    return INVERTER_OPTIONS_KVA[-1]


def battery_for_backup(
    backup_hours: float,
    backup_load_kw: float,
    settings: Settings | None = None,
) -> dict:
    """Battery bank needed to carry ``backup_load_kw`` for the hours.

    Returns nameplate kWh required (after depth-of-discharge), the
    chosen standard size, the equivalent Ah at 48 V, and how many
    common 12 V 185 Ah tubular batteries that roughly equals.
    """
    settings = settings or get_settings()
    hours = _require_non_negative("backup_hours", backup_hours)
    if hours == 0:
        return {
            "backup_hours": 0.0, "backup_load_kw": 0.0,
            "usable_kwh_needed": 0.0, "nameplate_kwh_needed": 0.0,
            "battery_kwh": 0.0, "battery_ah_48v": 0,
            "tubular_12v_185ah_units": 0,
        }
    load = _require_positive("backup_load_kw", backup_load_kw)
    usable = hours * load
    nameplate = usable / settings.battery_depth_of_discharge
    chosen = next((o for o in BATTERY_OPTIONS_KWH if o >= nameplate), BATTERY_OPTIONS_KWH[-1])
    return {
        "backup_hours": hours,
        "backup_load_kw": round(load, 2),
        "usable_kwh_needed": round(usable, 2),
        "nameplate_kwh_needed": round(nameplate, 2),
        "battery_kwh": chosen,
        "battery_ah_48v": round(chosen * 1000 / 48),
        # 12 V x 185 Ah = 2.22 kWh each; a 48 V bank needs strings of 4.
        "tubular_12v_185ah_units": math.ceil(chosen / 2.22 / 4) * 4,
        "meets_backup_need": chosen >= nameplate,
    }


@dataclass
class CostBreakdown:
    panels_pkr: float
    inverter_pkr: float
    battery_pkr: float
    installation_pkr: float
    total_pkr: float

    def to_dict(self) -> dict:
        return {k: round(v) for k, v in self.__dict__.items()}


def cost_breakdown(
    panel_count: int,
    inverter_kva: float,
    battery_kwh: float,
    settings: Settings | None = None,
) -> CostBreakdown:
    settings = settings or get_settings()
    if panel_count < 0 or inverter_kva < 0 or battery_kwh < 0:
        raise ValueError("equipment sizes cannot be negative")
    panels = panel_count * settings.panel_price_pkr
    inverter = inverter_kva * settings.inverter_price_per_kva_pkr
    battery = battery_kwh * settings.battery_price_per_kwh_pkr
    installation = (panels + inverter + battery) * settings.installation_fraction
    return CostBreakdown(panels, inverter, battery, installation,
                         panels + inverter + battery + installation)


# --------------------------------------------------------------- savings

def savings_and_payback(
    monthly_generation_kwh_value: float,
    monthly_consumption_kwh: float,
    tariff_pkr: float,
    total_cost_pkr: float,
    settings: Settings | None = None,
) -> dict:
    settings = settings or get_settings()
    generation = _require_non_negative("monthly_generation_kwh", monthly_generation_kwh_value)
    consumption = _require_positive("monthly_consumption_kwh", monthly_consumption_kwh)
    tariff = _require_positive("tariff_pkr", tariff_pkr)
    cost = _require_non_negative("total_cost_pkr", total_cost_pkr)

    self_consumed = min(generation, consumption)
    exported = max(0.0, generation - consumption)
    monthly_saving = self_consumed * tariff + exported * settings.export_rate_pkr
    annual_saving = monthly_saving * 12
    maintenance = cost * settings.maintenance_fraction_per_year
    net_annual = annual_saving - maintenance
    payback = cost / net_annual if net_annual > 0 else None

    lifetime_net = -cost
    for year in range(settings.system_lifetime_years):
        tariff_factor = (1 + settings.tariff_escalation_per_year) ** year
        output_factor = (1 - settings.panel_degradation_per_year) ** year
        lifetime_net += annual_saving * tariff_factor * output_factor - maintenance

    co2_year = generation * 12 * settings.co2_kg_per_kwh
    return {
        "self_consumed_kwh_month": round(self_consumed, 1),
        "exported_kwh_month": round(exported, 1),
        "monthly_bill_saving_pkr": round(monthly_saving),
        "annual_saving_pkr": round(annual_saving),
        "maintenance_pkr_year": round(maintenance),
        "payback_years": round(payback, 2) if payback is not None else None,
        "lifetime_years": settings.system_lifetime_years,
        "lifetime_net_saving_pkr": round(lifetime_net),
        "co2_avoided_kg_year": round(co2_year),
        "co2_avoided_tonnes_lifetime": round(co2_year * settings.system_lifetime_years / 1000, 2),
    }


# -------------------------------------------------------------- estimate

@dataclass
class SystemEstimate:
    city: str
    peak_sun_hours: float
    monthly_units_kwh: float
    panel_count: int
    panel_watt: int
    system_kwp: float
    inverter_kva: float
    battery: dict
    monthly_generation_kwh: float
    coverage_fraction: float
    roof_area_needed_sqft: float
    cost: CostBreakdown
    savings: dict
    tariff_pkr: float
    peak_load_kw: float
    warnings: list[str] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "city": self.city,
            "peak_sun_hours": self.peak_sun_hours,
            "peak_sun_hours_basis": "approximate annual-average planning value, not a guarantee",
            "monthly_units_kwh": round(self.monthly_units_kwh, 1),
            "panel_count": self.panel_count,
            "panel_watt": self.panel_watt,
            "system_kwp": round(self.system_kwp, 2),
            "inverter_kva": self.inverter_kva,
            "battery": self.battery,
            "monthly_generation_kwh": round(self.monthly_generation_kwh, 1),
            "coverage_percent": round(self.coverage_fraction * 100, 1),
            "roof_area_needed_sqft": round(self.roof_area_needed_sqft),
            "cost_breakdown_pkr": self.cost.to_dict(),
            "total_cost_pkr": round(self.cost.total_pkr),
            "tariff_pkr_per_unit": self.tariff_pkr,
            "peak_load_kw": round(self.peak_load_kw, 2),
            **self.savings,
            "warnings": self.warnings,
            "disclaimer": (
                "Planning estimate only. Prices are configurable defaults, "
                "not live market quotes. Get a site survey and written "
                "quotes before buying."
            ),
        }


def resolve_consumption(
    monthly_units_kwh: float | None,
    appliances: list[dict] | None,
    settings: Settings,
) -> tuple[float, float]:
    """Return (monthly units, peak load kW) from units and/or appliances."""
    if monthly_units_kwh is None and not appliances:
        raise ValueError("provide monthly_units_kwh or an appliance list")
    if appliances:
        load = appliance_load(appliances, settings)
        units = _require_positive("monthly_units_kwh", monthly_units_kwh) \
            if monthly_units_kwh is not None else load.monthly_units_kwh
        return units, load.peak_load_kw
    units = _require_positive("monthly_units_kwh", monthly_units_kwh)
    return units, estimate_peak_load_kw(units)


def default_backup_load_kw(peak_load_kw: float) -> float:
    """Essential-load heuristic: ~40% of peak (fans, lights, fridge)."""
    return max(0.3, peak_load_kw * 0.4)


def build_estimate(
    *,
    panel_count: int,
    inverter_kva: float,
    battery_kwh: float,
    monthly_units_kwh: float,
    city: str | None = None,
    peak_load_kw: float | None = None,
    backup_hours: float = 0.0,
    backup_load_kw: float | None = None,
    tariff_pkr: float | None = None,
    roof_area_sqft: float | None = None,
    budget_pkr: float | None = None,
    panel_watt: int | None = None,
    settings: Settings | None = None,
) -> SystemEstimate:
    """Assemble a full estimate for an explicit equipment configuration."""
    settings = settings or get_settings()
    profile = get_city(city)
    units = _require_positive("monthly_units_kwh", monthly_units_kwh)
    if not isinstance(panel_count, int) or isinstance(panel_count, bool) \
            or not (1 <= panel_count <= MAX_PANELS):
        raise ValueError(f"panel_count must be between 1 and {MAX_PANELS}")
    _require_positive("inverter_kva", inverter_kva)
    _require_non_negative("battery_kwh", battery_kwh)
    tariff = settings.default_tariff_pkr if tariff_pkr is None \
        else _require_positive("tariff_pkr", tariff_pkr)
    peak = peak_load_kw if peak_load_kw else estimate_peak_load_kw(units)
    watts = panel_watt or settings.panel_watt
    system_kwp = panel_count * watts / 1000.0
    generation = monthly_generation_kwh(panel_count, profile.peak_sun_hours, watts, settings)

    if backup_hours and backup_hours > 0:
        battery = battery_for_backup(
            backup_hours, backup_load_kw or default_backup_load_kw(peak), settings)
        battery["battery_kwh"] = battery_kwh
        battery["battery_ah_48v"] = round(battery_kwh * 1000 / 48)
        battery["tubular_12v_185ah_units"] = math.ceil(battery_kwh / 2.22 / 4) * 4 if battery_kwh else 0
        battery["meets_backup_need"] = battery_kwh >= battery["nameplate_kwh_needed"]
    else:
        battery = battery_for_backup(0, 0, settings)
        battery["battery_kwh"] = battery_kwh

    cost = cost_breakdown(panel_count, inverter_kva, battery_kwh, settings)
    savings = savings_and_payback(generation, units, tariff, cost.total_pkr, settings)
    warnings: list[str] = []
    roof_needed = roof_area_needed_sqft(panel_count, settings)
    if roof_area_sqft is not None and roof_needed > roof_area_sqft:
        warnings.append(
            f"Needs about {roof_needed:.0f} sq ft of roof but only "
            f"{roof_area_sqft:.0f} sq ft was given.")
    if budget_pkr is not None and cost.total_pkr > budget_pkr:
        warnings.append(
            f"Estimated cost PKR {cost.total_pkr:,.0f} exceeds the budget "
            f"of PKR {budget_pkr:,.0f}.")
    if generation > units * 1.3:
        warnings.append(
            "Generation is well above consumption; surplus value depends "
            "on net-metering export credit, which is lower than the import tariff.")
    if backup_hours and not battery.get("meets_backup_need", True):
        warnings.append("Battery is smaller than the requested backup need.")
    if savings["payback_years"] is not None and savings["payback_years"] > 10:
        warnings.append("Payback is over 10 years at these prices/tariff; check inputs.")

    return SystemEstimate(
        city=profile.name,
        peak_sun_hours=profile.peak_sun_hours,
        monthly_units_kwh=units,
        panel_count=panel_count,
        panel_watt=watts,
        system_kwp=system_kwp,
        inverter_kva=inverter_kva,
        battery=battery,
        monthly_generation_kwh=generation,
        coverage_fraction=generation / units,
        roof_area_needed_sqft=roof_needed,
        cost=cost,
        savings=savings,
        tariff_pkr=tariff,
        peak_load_kw=peak,
        warnings=warnings,
    )


def estimate_system(
    monthly_units_kwh: float | None = None,
    appliances: list[dict] | None = None,
    city: str | None = None,
    roof_area_sqft: float | None = None,
    budget_pkr: float | None = None,
    backup_hours: float = 0.0,
    backup_load_kw: float | None = None,
    tariff_pkr: float | None = None,
    target_coverage: float = 0.9,
    panel_watt: int | None = None,
    settings: Settings | None = None,
) -> SystemEstimate:
    """Straightforward sizing: panels for the target coverage (roof-capped),
    standard inverter, battery for the requested backup hours."""
    settings = settings or get_settings()
    if not (0 < target_coverage <= 1.5):
        raise ValueError("target_coverage must be between 0 and 1.5 (e.g. 0.9 for 90%)")
    _require_non_negative("backup_hours", backup_hours)
    if backup_hours > 24:
        raise ValueError("backup_hours cannot exceed 24")
    if roof_area_sqft is not None:
        _require_positive("roof_area_sqft", roof_area_sqft)
    if budget_pkr is not None:
        _require_positive("budget_pkr", budget_pkr)
    profile = get_city(city)
    units, peak = resolve_consumption(monthly_units_kwh, appliances, settings)
    watts = panel_watt or settings.panel_watt

    panels = required_panels(units * target_coverage, profile.peak_sun_hours, watts, settings)
    if roof_area_sqft is not None:
        panels = min(panels, max(1, max_panels_for_roof(roof_area_sqft, settings)))
    panels = min(panels, MAX_PANELS)
    inverter = choose_inverter_kva(panels * watts / 1000.0, peak)
    battery = battery_for_backup(
        backup_hours, backup_load_kw or default_backup_load_kw(peak), settings) \
        if backup_hours else battery_for_backup(0, 0, settings)
    return build_estimate(
        panel_count=panels, inverter_kva=inverter,
        battery_kwh=battery["battery_kwh"], monthly_units_kwh=units,
        city=profile.name, peak_load_kw=peak, backup_hours=backup_hours,
        backup_load_kw=backup_load_kw, tariff_pkr=tariff_pkr,
        roof_area_sqft=roof_area_sqft, budget_pkr=budget_pkr,
        panel_watt=watts, settings=settings,
    )


def naive_rule_of_thumb(
    monthly_units_kwh: float,
    city: str | None = None,
    backup_hours: float = 0.0,
    tariff_pkr: float | None = None,
    panel_watt: int | None = None,
    settings: Settings | None = None,
) -> SystemEstimate:
    """Common dealer rule of thumb, used as the evaluation baseline.

    "1 kW of solar for every 150 units a month", inverter equal to the
    system size rounded up, and a crude 1 kWh of battery per backup
    hour. It ignores city sun hours, roof, budget and peak load.
    """
    settings = settings or get_settings()
    units = _require_positive("monthly_units_kwh", monthly_units_kwh)
    watts = panel_watt or settings.panel_watt
    kwp_needed = units / 150.0
    panels = max(1, math.ceil(kwp_needed * 1000 / watts))
    inverter = choose_inverter_kva(panels * watts / 1000.0)
    battery_kwh = 0.0
    if backup_hours:
        needed = backup_hours * 1.0
        battery_kwh = next((o for o in BATTERY_OPTIONS_KWH if o >= needed),
                           BATTERY_OPTIONS_KWH[-1])
    return build_estimate(
        panel_count=min(panels, MAX_PANELS), inverter_kva=inverter,
        battery_kwh=battery_kwh, monthly_units_kwh=units, city=city,
        backup_hours=backup_hours, tariff_pkr=tariff_pkr,
        panel_watt=watts, settings=settings,
    )
