"""Discrete configuration search / optimizer.

Searches every combination of panel count x standard inverter size x
standard battery size and picks the cheapest configuration that:

- covers at least ``target_coverage`` of monthly consumption,
- fits the roof (if given),
- fits the budget (if given),
- carries the requested backup load for the requested hours
  (battery nameplate must meet the depth-of-discharge-adjusted need),
- uses an inverter that can handle the panels and the peak load.

If no configuration satisfies everything, it returns the best-effort
configuration (highest coverage within roof/budget, then cheapest)
with ``feasible=False`` and explicit reasons - it never silently
pretends an infeasible request was met.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from .config import Settings, get_settings
from .data import get_city
from .sizing import (
    BATTERY_OPTIONS_KWH,
    INVERTER_OPTIONS_KVA,
    MAX_PANELS,
    SystemEstimate,
    battery_for_backup,
    build_estimate,
    cost_breakdown,
    default_backup_load_kw,
    max_panels_for_roof,
    monthly_generation_kwh,
    required_panels,
    resolve_consumption,
)


@dataclass
class OptimizationResult:
    feasible: bool
    estimate: SystemEstimate
    target_coverage: float
    configurations_evaluated: int
    reasons: list[str] = field(default_factory=list)
    alternatives: list[dict] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "feasible": self.feasible,
            "target_coverage_percent": round(self.target_coverage * 100, 1),
            "configurations_evaluated": self.configurations_evaluated,
            "reasons": self.reasons,
            "recommendation": self.estimate.to_dict(),
            "alternatives": self.alternatives,
        }


def _inverter_compatible(inverter_kva: float, panel_kwp: float, peak_load_kw: float) -> bool:
    # Must handle ~90% of panel DC and peak load with headroom, and not
    # be absurdly oversized for the array (wasted money).
    return inverter_kva >= panel_kwp * 0.9 \
        and inverter_kva >= peak_load_kw * 1.25 \
        and inverter_kva <= max(panel_kwp * 1.6, peak_load_kw * 2.0, 3.0)


def optimize_system(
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
) -> OptimizationResult:
    settings = settings or get_settings()
    if not (0 < target_coverage <= 1.5):
        raise ValueError("target_coverage must be between 0 and 1.5 (e.g. 0.9 for 90%)")
    if backup_hours < 0 or backup_hours > 24:
        raise ValueError("backup_hours must be between 0 and 24")
    if roof_area_sqft is not None and roof_area_sqft <= 0:
        raise ValueError("roof_area_sqft must be positive")
    if budget_pkr is not None and budget_pkr <= 0:
        raise ValueError("budget_pkr must be positive")

    profile = get_city(city)
    units, peak = resolve_consumption(monthly_units_kwh, appliances, settings)
    watts = panel_watt or settings.panel_watt
    tariff = settings.default_tariff_pkr if tariff_pkr is None else tariff_pkr
    if tariff <= 0:
        raise ValueError("tariff_pkr must be positive")

    backup_need = battery_for_backup(
        backup_hours, backup_load_kw or default_backup_load_kw(peak), settings) \
        if backup_hours else battery_for_backup(0, 0, settings)
    min_battery = backup_need["nameplate_kwh_needed"]
    battery_options = [0.0] if not backup_hours else \
        [b for b in BATTERY_OPTIONS_KWH if b >= min_battery] or [BATTERY_OPTIONS_KWH[-1]]

    # Never search absurd oversizing: a little past 120% coverage is enough
    # to show alternatives; the roof may cap it lower.
    panel_cap = min(MAX_PANELS,
                    required_panels(units * max(target_coverage, 1.2),
                                    profile.peak_sun_hours, watts, settings) + 2)
    if roof_area_sqft is not None:
        panel_cap = min(panel_cap, max(1, max_panels_for_roof(roof_area_sqft, settings)))

    candidates: list[dict] = []
    evaluated = 0
    for panels in range(1, panel_cap + 1):
        generation = monthly_generation_kwh(panels, profile.peak_sun_hours, watts, settings)
        coverage = generation / units
        panel_kwp = panels * watts / 1000.0
        for inverter in INVERTER_OPTIONS_KVA:
            if not _inverter_compatible(inverter, panel_kwp, peak):
                continue
            for battery in battery_options:
                evaluated += 1
                cost = cost_breakdown(panels, inverter, battery, settings).total_pkr
                candidates.append({
                    "panel_count": panels, "inverter_kva": inverter,
                    "battery_kwh": battery, "generation": generation,
                    "coverage": coverage, "cost": cost,
                })

    if not candidates:  # e.g. peak load larger than every inverter option
        raise ValueError(
            "no compatible inverter for this peak load; split the load or "
            "consult an installer for a larger commercial inverter")

    def within_budget(c: dict) -> bool:
        return budget_pkr is None or c["cost"] <= budget_pkr

    feasible_pool = [c for c in candidates
                     if c["coverage"] >= target_coverage and within_budget(c)
                     and c["battery_kwh"] >= min_battery]
    reasons: list[str] = []
    if feasible_pool:
        # Cheapest first; tie-break higher coverage, then fewer panels.
        feasible_pool.sort(key=lambda c: (c["cost"], -c["coverage"], c["panel_count"]))
        chosen, feasible = feasible_pool[0], True
    else:
        feasible = False
        affordable = [c for c in candidates if within_budget(c)]
        if affordable:
            # Best effort within budget: highest coverage, then cheapest.
            pool = affordable
            pool.sort(key=lambda c: (-c["coverage"], c["cost"]))
        else:
            # Nothing fits the budget at all: show the cheapest possible
            # configuration, not the biggest one.
            pool = sorted(candidates, key=lambda c: c["cost"])
        chosen = pool[0]
        max_coverage = max(c["coverage"] for c in candidates)
        if max_coverage < target_coverage:
            reasons.append(
                f"Roof/panel limit caps coverage at {max_coverage * 100:.0f}% "
                f"of consumption, below the {target_coverage * 100:.0f}% target.")
        if budget_pkr is not None:
            meeting = [c for c in candidates if c["coverage"] >= target_coverage]
            if meeting and min(c["cost"] for c in meeting) > budget_pkr:
                reasons.append(
                    f"Cheapest configuration meeting the target costs about "
                    f"PKR {min(c['cost'] for c in meeting):,.0f}, above the "
                    f"budget of PKR {budget_pkr:,.0f}.")
            if not affordable:
                reasons.append(
                    f"Even the smallest configuration (about "
                    f"PKR {min(c['cost'] for c in candidates):,.0f}) exceeds "
                    f"the budget of PKR {budget_pkr:,.0f}.")
        if not reasons:
            reasons.append("No configuration met all constraints; showing best effort.")

    estimate = build_estimate(
        panel_count=chosen["panel_count"], inverter_kva=chosen["inverter_kva"],
        battery_kwh=chosen["battery_kwh"], monthly_units_kwh=units,
        city=profile.name, peak_load_kw=peak, backup_hours=backup_hours,
        backup_load_kw=backup_load_kw, tariff_pkr=tariff,
        roof_area_sqft=roof_area_sqft, budget_pkr=budget_pkr,
        panel_watt=watts, settings=settings,
    )

    # Alternatives: next-cheapest distinct panel counts that also meet
    # the target (or best-effort pool), so the user sees the trade-off.
    alt_pool = feasible_pool if feasible else pool
    alternatives: list[dict] = []
    seen_panels = {chosen["panel_count"]}
    for cand in alt_pool:
        if cand["panel_count"] in seen_panels:
            continue
        seen_panels.add(cand["panel_count"])
        alternatives.append({
            "panel_count": cand["panel_count"],
            "inverter_kva": cand["inverter_kva"],
            "battery_kwh": cand["battery_kwh"],
            "coverage_percent": round(cand["coverage"] * 100, 1),
            "total_cost_pkr": round(cand["cost"]),
        })
        if len(alternatives) >= 3:
            break

    return OptimizationResult(
        feasible=feasible, estimate=estimate,
        target_coverage=target_coverage,
        configurations_evaluated=evaluated,
        reasons=reasons, alternatives=alternatives,
    )
