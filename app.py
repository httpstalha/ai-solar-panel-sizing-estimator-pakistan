"""Streamlit UI: solar sizing estimator + optimizer.

Run:  streamlit run app.py
Planning estimates only - prices are configurable defaults, not live
market quotes, and peak-sun-hours are approximate planning values.
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "src"))

import streamlit as st  # noqa: E402

from solar_sizing_estimator.advisory import explain  # noqa: E402
from solar_sizing_estimator.data import CITY_PROFILES  # noqa: E402
from solar_sizing_estimator.optimizer import optimize_system  # noqa: E402

st.set_page_config(page_title="Solar Sizing Estimator - Pakistan", page_icon="☀️")
st.title("☀️ AI Solar Panel Sizing Estimator — Pakistan")
st.caption(
    "Offline planning estimate: panels, inverter, battery, bill savings, "
    "payback and CO2, explained in English and Roman Urdu. Prices are "
    "configurable defaults, not live market quotes, and peak-sun-hours "
    "are approximate annual averages — get a site survey before buying."
)

with st.sidebar:
    st.header("Your home / business")
    city = st.selectbox("City", sorted(CITY_PROFILES), index=sorted(CITY_PROFILES).index("Lahore"))
    units = st.number_input("Monthly units (kWh)", min_value=50, max_value=10000, value=600, step=50)
    tariff = st.number_input("Tariff (PKR/unit, incl. taxes)", min_value=1.0, value=60.0, step=1.0)
    roof = st.number_input("Roof area (sq ft, 0 = unknown)", min_value=0, value=800, step=50)
    budget = st.number_input("Budget (PKR, 0 = no limit)", min_value=0, value=0, step=50000)
    backup_hours = st.slider("Backup hours needed (load shedding)", 0, 12, 4)
    target = st.slider("Target coverage of consumption (%)", 30, 120, 90) / 100

try:
    result = optimize_system(
        monthly_units_kwh=float(units), city=city,
        roof_area_sqft=float(roof) or None, budget_pkr=float(budget) or None,
        backup_hours=float(backup_hours), tariff_pkr=float(tariff),
        target_coverage=target,
    )
except ValueError as exc:
    st.error(str(exc))
    st.stop()

e = result.estimate
d = e.to_dict()
if not result.feasible:
    st.warning("Constraints could not all be met — best-effort option shown. "
               + " ".join(result.reasons))

col1, col2, col3, col4 = st.columns(4)
col1.metric("System size", f"{d['system_kwp']} kWp", f"{d['panel_count']} panels")
col2.metric("Inverter", f"{d['inverter_kva']:g} kVA")
col3.metric("Battery", f"{d['battery']['battery_kwh']:g} kWh")
col4.metric("Coverage", f"{d['coverage_percent']}%")

col1, col2, col3, col4 = st.columns(4)
col1.metric("Estimated cost", f"PKR {d['total_cost_pkr']:,}")
col2.metric("Monthly saving", f"PKR {d['monthly_bill_saving_pkr']:,}")
col3.metric("Payback", f"{d['payback_years']} years" if d["payback_years"] else "—")
col4.metric("CO2 avoided / year", f"{d['co2_avoided_kg_year']:,} kg")

st.subheader("Cost breakdown (PKR, planning defaults)")
st.table([{"Item": k.replace("_pkr", "").title(), "PKR": f"{v:,}"}
          for k, v in d["cost_breakdown_pkr"].items()])

explanation = explain(e, result.feasible, result.reasons)
st.subheader("Summary")
st.write(explanation["english"]["summary"])
st.subheader("Roman Urdu summary")
st.write(explanation["roman_urdu"]["summary"])
for warning in d["warnings"]:
    st.warning(warning)
st.caption(explanation["english"]["disclaimer"])
st.caption(f"Optimizer evaluated {result.configurations_evaluated} configurations. "
           f"Alternatives: {result.alternatives}")
