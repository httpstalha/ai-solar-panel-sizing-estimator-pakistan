"""Explainable summaries in English and Roman Urdu."""

from __future__ import annotations

from .sizing import SystemEstimate

DISCLAIMER_EN = (
    "Planning estimate only: prices are configurable defaults, not live "
    "market quotes, and peak-sun-hours are approximate annual averages. "
    "Get a site survey (shading, roof strength, wiring) and written "
    "quotes from installers before buying."
)
DISCLAIMER_ROMAN_URDU = (
    "Ye sirf planning estimate hai: qeematein configurable defaults hain, "
    "live market quotes nahi, aur peak-sun-hours takreeban saal bhar ki "
    "average hain. Kharidne se pehle site survey (saya, chhat ki mazbooti, "
    "wiring) aur installers se likhi hui quotes zaroor lein."
)


def _pkr(value: float) -> str:
    return f"PKR {value:,.0f}"


def explain_en(estimate: SystemEstimate, feasible: bool | None = None,
               reasons: list[str] | None = None) -> dict:
    e = estimate
    s = e.savings
    lines = [
        f"For {e.monthly_units_kwh:.0f} units/month in {e.city} "
        f"(~{e.peak_sun_hours} peak sun hours/day, approximate), a "
        f"{e.system_kwp:.2f} kWp system ({e.panel_count} x {e.panel_watt} W panels) "
        f"with a {e.inverter_kva:g} kVA inverter is recommended.",
        f"Expected generation is about {e.monthly_generation_kwh:.0f} units/month, "
        f"covering roughly {e.coverage_fraction * 100:.0f}% of consumption, "
        f"needing about {e.roof_area_needed_sqft:.0f} sq ft of roof.",
    ]
    if e.battery.get("battery_kwh"):
        lines.append(
            f"Battery: {e.battery['battery_kwh']:g} kWh "
            f"(~{e.battery['battery_ah_48v']} Ah at 48 V, about "
            f"{e.battery['tubular_12v_185ah_units']} x 12 V 185 Ah tubular batteries) "
            f"for {e.battery['backup_hours']:g} hours of backup at "
            f"~{e.battery['backup_load_kw']:g} kW essential load.")
    else:
        lines.append("No battery included: this is a grid-tied (net-metering style) "
                     "setup, so it will not run during load shedding.")
    lines.append(
        f"Estimated cost {_pkr(e.cost.total_pkr)}; expected bill saving about "
        f"{_pkr(s['monthly_bill_saving_pkr'])}/month at {_pkr(e.tariff_pkr)}/unit.")
    if s["payback_years"] is not None:
        lines.append(f"Simple payback is about {s['payback_years']:.1f} years; "
                     f"25-year net saving about {_pkr(s['lifetime_net_saving_pkr'])} "
                     f"after maintenance, with tariff escalation and panel degradation "
                     "(nominal PKR, not inflation-adjusted).")
    lines.append(f"CO2 avoided: about {s['co2_avoided_kg_year']:,} kg/year "
                 f"({s['co2_avoided_tonnes_lifetime']} tonnes over 25 years).")
    if feasible is False:
        lines.append("Note: your constraints could not all be met; this is the "
                     "best-effort option. " + " ".join(reasons or []))
    lines.extend(e.warnings)
    return {"language": "en", "summary": " ".join(lines), "lines": lines,
            "disclaimer": DISCLAIMER_EN}


def explain_roman_urdu(estimate: SystemEstimate, feasible: bool | None = None,
                       reasons: list[str] | None = None) -> dict:
    e = estimate
    s = e.savings
    lines = [
        f"{e.city} mein {e.monthly_units_kwh:.0f} units mahina ke liye "
        f"(takreeban {e.peak_sun_hours} peak sun hours rozana) "
        f"{e.system_kwp:.2f} kWp system ({e.panel_count} x {e.panel_watt} W panels) "
        f"aur {e.inverter_kva:g} kVA inverter tajweez hai.",
        f"Takreeban {e.monthly_generation_kwh:.0f} units mahina banein ge, yani "
        f"khapat ka lagbhag {e.coverage_fraction * 100:.0f}%, aur chhat par "
        f"takreeban {e.roof_area_needed_sqft:.0f} sq ft jagah chahiye hogi.",
    ]
    if e.battery.get("battery_kwh"):
        lines.append(
            f"Battery: {e.battery['battery_kwh']:g} kWh "
            f"(48 V par takreeban {e.battery['battery_ah_48v']} Ah, yani lagbhag "
            f"{e.battery['tubular_12v_185ah_units']} adad 12 V 185 Ah tubular batteries), "
            f"jo {e.battery['backup_hours']:g} ghante backup degi takreeban "
            f"{e.battery['backup_load_kw']:g} kW zaroori load par.")
    else:
        lines.append("Battery shamil nahi hai: ye grid-tied (net metering) system hai, "
                     "load shedding mein nahi chalega.")
    lines.append(
        f"Takreeban laagat {_pkr(e.cost.total_pkr)} hai aur bill mein mahina "
        f"takreeban {_pkr(s['monthly_bill_saving_pkr'])} ki bachat hogi "
        f"({_pkr(e.tariff_pkr)}/unit ke hisab se).")
    if s["payback_years"] is not None:
        lines.append(f"Laagat takreeban {s['payback_years']:.1f} saal mein poori ho jayegi; "
                     f"25 saal ki kul bachat takreeban "
                     f"{_pkr(s['lifetime_net_saving_pkr'])} hogi.")
    lines.append(f"CO2 mein kami: saal bhar takreeban {s['co2_avoided_kg_year']:,} kg "
                 f"(25 saal mein {s['co2_avoided_tonnes_lifetime']} tonnes).")
    if feasible is False:
        lines.append("Note: aap ki tamam shartein poori nahi ho sakin; ye behtareen "
                     "mumkin option hai.")
    return {"language": "roman_urdu", "summary": " ".join(lines), "lines": lines,
            "disclaimer": DISCLAIMER_ROMAN_URDU}


def explain(estimate: SystemEstimate, feasible: bool | None = None,
            reasons: list[str] | None = None) -> dict:
    return {
        "english": explain_en(estimate, feasible, reasons),
        "roman_urdu": explain_roman_urdu(estimate, feasible, reasons),
    }
