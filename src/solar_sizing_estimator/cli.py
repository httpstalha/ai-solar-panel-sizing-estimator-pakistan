"""Command-line interface.

Examples:
    python -m solar_sizing_estimator.cli estimate --units 600 --city Lahore --backup-hours 4
    python -m solar_sizing_estimator.cli optimize --units 900 --city Bahawalpur --roof 800 --budget 1200000
    python -m solar_sizing_estimator.cli cities
    python -m solar_sizing_estimator.cli appliances

Add ``--json`` to any subcommand for machine-readable output.
Planning estimates only - not market quotes; get a site survey.
"""

from __future__ import annotations

import argparse
import json
import sys

from .advisory import explain
from .data import list_appliances, list_cities
from .optimizer import optimize_system
from .sizing import estimate_system


def _emit(payload: dict, as_json: bool, human_lines: list[str]) -> None:
    if as_json:
        print(json.dumps(payload, indent=2))
    else:
        print("\n".join(human_lines))


def _common(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--units", type=float, required=True,
                        help="Monthly consumption in units (kWh)")
    parser.add_argument("--city", default="Lahore")
    parser.add_argument("--roof", type=float, default=None, help="Roof area, sq ft")
    parser.add_argument("--budget", type=float, default=None, help="Budget, PKR")
    parser.add_argument("--backup-hours", type=float, default=0.0)
    parser.add_argument("--backup-load-kw", type=float, default=None)
    parser.add_argument("--tariff", type=float, default=None,
                        help="Effective PKR per unit incl. taxes")
    parser.add_argument("--target-coverage", type=float, default=0.9)
    parser.add_argument("--panel-watt", type=int, default=None)
    parser.add_argument("--json", action="store_true")


def _kwargs(args: argparse.Namespace) -> dict:
    return {
        "monthly_units_kwh": args.units, "city": args.city,
        "roof_area_sqft": args.roof, "budget_pkr": args.budget,
        "backup_hours": args.backup_hours, "backup_load_kw": args.backup_load_kw,
        "tariff_pkr": args.tariff, "target_coverage": args.target_coverage,
        "panel_watt": args.panel_watt,
    }


def _human(estimate_dict: dict, explanation: dict) -> list[str]:
    return [
        f"System: {estimate_dict['system_kwp']} kWp "
        f"({estimate_dict['panel_count']} x {estimate_dict['panel_watt']} W), "
        f"inverter {estimate_dict['inverter_kva']:g} kVA, "
        f"battery {estimate_dict['battery']['battery_kwh']:g} kWh",
        f"Generation: ~{estimate_dict['monthly_generation_kwh']} units/month "
        f"({estimate_dict['coverage_percent']}% of consumption)",
        f"Estimated cost: PKR {estimate_dict['total_cost_pkr']:,}; "
        f"saving ~PKR {estimate_dict['monthly_bill_saving_pkr']:,}/month; "
        f"payback ~{estimate_dict['payback_years']} years",
        f"Summary: {explanation['english']['summary']}",
        f"Roman Urdu: {explanation['roman_urdu']['summary']}",
        f"Disclaimer: {explanation['english']['disclaimer']}",
    ]


def _cmd_estimate(args: argparse.Namespace) -> int:
    try:
        result = estimate_system(**_kwargs(args))
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    payload = {**result.to_dict(), "explanation": explain(result)}
    _emit(payload, args.json, _human(payload, payload["explanation"]))
    return 0


def _cmd_optimize(args: argparse.Namespace) -> int:
    try:
        result = optimize_system(**_kwargs(args))
    except ValueError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 2
    payload = result.to_dict()
    payload["explanation"] = explain(result.estimate, result.feasible, result.reasons)
    lines = [f"Feasible: {result.feasible} "
             f"({result.configurations_evaluated} configurations evaluated)"]
    lines += [f"Reason: {r}" for r in result.reasons]
    lines += _human(payload["recommendation"], payload["explanation"])
    _emit(payload, args.json, lines)
    return 0


def _cmd_cities(args: argparse.Namespace) -> int:
    rows = list_cities()
    _emit({"cities": rows}, args.json,
          [f"{r['name']} ({r['province']}): ~{r['peak_sun_hours']} peak sun hours/day "
           f"- {r['note']}" for r in rows])
    return 0


def _cmd_appliances(args: argparse.Namespace) -> int:
    rows = list_appliances()
    _emit({"appliances": rows}, args.json,
          [f"{r['key']}: {r['name']}, {r['watts']:g} W, "
           f"~{r['typical_hours_per_day']:g} h/day" for r in rows])
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="solar-sizing-estimator",
        description="Rooftop solar sizing estimator for Pakistan (planning estimates).")
    sub = parser.add_subparsers(dest="command", required=True)
    _common(sub.add_parser("estimate", help="Straightforward sizing"))
    _common(sub.add_parser("optimize", help="Cheapest config meeting constraints"))
    sub.add_parser("cities", help="List cities + peak sun hours").add_argument(
        "--json", action="store_true")
    sub.add_parser("appliances", help="List appliance defaults").add_argument(
        "--json", action="store_true")
    args = parser.parse_args(argv)
    handlers = {"estimate": _cmd_estimate, "optimize": _cmd_optimize,
                "cities": _cmd_cities, "appliances": _cmd_appliances}
    return handlers[args.command](args)


if __name__ == "__main__":
    raise SystemExit(main())
