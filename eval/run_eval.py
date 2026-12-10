"""Offline evaluation: optimizer vs naive dealer rule of thumb.

On seeded synthetic households, compare:

- Optimizer: cheapest discrete configuration covering >=90% of
  monthly consumption within roof and budget, battery sized for the
  requested backup.
- Naive baseline: "1 kW per 150 units/month", inverter = system size,
  1 kWh battery per backup hour - ignoring city sun hours, roof,
  budget and peak load.

Both are costed with the same planning-default prices, so the
comparison is about sizing quality, not prices. Writes
eval/results.json (generated artifact, git-ignored) and prints a
summary. Numbers describe behaviour on synthetic households only.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from solar_sizing_estimator.config import get_settings  # noqa: E402
from solar_sizing_estimator.data import generate_households  # noqa: E402
from solar_sizing_estimator.optimizer import optimize_system  # noqa: E402
from solar_sizing_estimator.sizing import naive_rule_of_thumb  # noqa: E402

TARGET_COVERAGE = 0.9


def _mean(values: list[float]) -> float:
    return sum(values) / len(values) if values else 0.0


def run() -> dict:
    settings = get_settings()
    households = generate_households(count=200, seed=settings.random_seed)

    opt = {"cost": [], "coverage": [], "payback": [], "meets_target": 0,
           "within_budget": 0, "within_roof": 0, "feasible": 0}
    naive = {"cost": [], "coverage": [], "payback": [], "meets_target": 0,
             "within_budget": 0, "within_roof": 0}

    for h in households:
        result = optimize_system(
            monthly_units_kwh=h["monthly_units_kwh"], city=h["city"],
            roof_area_sqft=h["roof_area_sqft"], budget_pkr=h["budget_pkr"],
            backup_hours=h["backup_hours"], tariff_pkr=h["tariff_pkr_per_unit"],
            target_coverage=TARGET_COVERAGE, settings=settings)
        e = result.estimate
        opt["cost"].append(e.cost.total_pkr)
        opt["coverage"].append(e.coverage_fraction)
        if e.savings["payback_years"]:
            opt["payback"].append(e.savings["payback_years"])
        opt["meets_target"] += e.coverage_fraction >= TARGET_COVERAGE
        opt["within_budget"] += e.cost.total_pkr <= h["budget_pkr"]
        opt["within_roof"] += e.roof_area_needed_sqft <= h["roof_area_sqft"]
        opt["feasible"] += result.feasible

        n = naive_rule_of_thumb(
            h["monthly_units_kwh"], city=h["city"],
            backup_hours=h["backup_hours"], tariff_pkr=h["tariff_pkr_per_unit"],
            settings=settings)
        naive["cost"].append(n.cost.total_pkr)
        naive["coverage"].append(n.coverage_fraction)
        if n.savings["payback_years"]:
            naive["payback"].append(n.savings["payback_years"])
        naive["meets_target"] += n.coverage_fraction >= TARGET_COVERAGE
        naive["within_budget"] += n.cost.total_pkr <= h["budget_pkr"]
        naive["within_roof"] += n.roof_area_needed_sqft <= h["roof_area_sqft"]

    total = len(households)

    def summarise(bucket: dict) -> dict:
        return {
            "mean_cost_pkr": round(_mean(bucket["cost"])),
            "mean_coverage_percent": round(_mean(bucket["coverage"]) * 100, 1),
            "mean_payback_years": round(_mean(bucket["payback"]), 2),
            "meets_target_percent": round(bucket["meets_target"] / total * 100, 1),
            "within_budget_percent": round(bucket["within_budget"] / total * 100, 1),
            "within_roof_percent": round(bucket["within_roof"] / total * 100, 1),
        }

    results = {
        "households": total,
        "target_coverage_percent": TARGET_COVERAGE * 100,
        "data": "synthetic seeded households (not survey data)",
        "optimizer": {**summarise(opt),
                      "fully_feasible_percent": round(opt["feasible"] / total * 100, 1)},
        "naive_rule_of_thumb": summarise(naive),
    }
    out = Path(__file__).resolve().parent / "results.json"
    out.write_text(json.dumps(results, indent=2), encoding="utf-8")
    return results


def main() -> int:
    results = run()
    print(json.dumps(results, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
