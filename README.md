# ☀️ AI Solar Panel Sizing Estimator — Pakistan

[![CI](https://github.com/httpstalha/ai-solar-panel-sizing-estimator-pakistan/actions/workflows/ci.yml/badge.svg)](https://github.com/httpstalha/ai-solar-panel-sizing-estimator-pakistan/actions/workflows/ci.yml)

An **offline, explainable rooftop-solar sizing estimator** for Pakistani homes and small businesses facing high electricity bills and load shedding. Enter your **monthly units (kWh)** — or an **appliance list** — plus city, roof area, budget, backup hours and tariff, and get a recommended **panel count/wattage, inverter size (kVA), battery bank (kWh / Ah)**, expected **monthly generation, bill savings, payback period, 25-year savings and CO₂ avoided**, explained in **English and Roman Urdu**.

A **discrete configuration optimizer** searches panel count × standard inverter sizes × standard battery sizes and picks the **cheapest configuration** that covers your target share of consumption within your roof and budget — or honestly reports that your constraints cannot all be met and shows the best-effort option with reasons.

The core is **pure Python (standard library only)**: transparent sizing formulas, a seeded synthetic household dataset, no external APIs, no API keys, no downloads.

> ⚠️ **Honesty first:** this is a **planning estimate, not a quote**. Prices are **configurable defaults in PKR, not live market quotes** — override them with current local quotes (see Configuration). Peak-sun-hours per city are **approximate annual-average planning values, not a guarantee** for any specific roof. The bundled household dataset is **synthetic**. Always get a **site survey** (shading, roof strength, wiring, net-metering eligibility) and written quotes from installers before buying.

## Table of contents

- [The problem](#the-problem)
- [Features](#features)
- [How it works](#how-it-works)
- [Quickstart](#quickstart)
- [API](#api)
- [CLI](#cli)
- [Evaluation](#evaluation)
- [Project structure](#project-structure)
- [Tech stack](#tech-stack)
- [Configuration](#configuration)
- [Limitations and roadmap](#limitations-and-roadmap)
- [Author](#author)

## The problem

Electricity in Pakistan is expensive, load shedding still hits many areas, and solar is the obvious answer — but most households have no idea what size system they actually need. Dealer quotes vary wildly: one says 3 kW, another 7 kW for the same house, batteries are quoted in confusing Ah numbers, and payback claims are rarely shown with their assumptions. Undersize and the bill barely moves; oversize and money is wasted on panels whose surplus is exported at a much lower rate than the import tariff.

This project turns a monthly bill into a decision:

- **What size?** Panels, inverter and battery sized from your units or appliance load, your city's sun hours, your roof and your budget.
- **What will it cost and save?** Itemised cost breakdown, monthly/annual bill saving, payback, 25-year net saving, CO₂ avoided — with every price and assumption visible and configurable.
- **What if my budget/roof is too small?** The optimizer says so plainly, explains why, and shows the best option that does fit.
- **Samajh nahi aaya?** Every recommendation is also explained in Roman Urdu.

## Features

| Feature | Detail |
|---|---|
| Two input modes | Monthly units (kWh) from your bill, or an appliance list (18 common Pakistani appliances with watt/hour defaults you can override) |
| City sun hours | Approximate peak-sun-hours for Karachi, Lahore, Islamabad, Rawalpindi, Bahawalpur, Multan, Faisalabad, Peshawar, Quetta, Hyderabad — labelled planning values, not guarantees |
| Configuration optimizer | Exhaustive search over panel count × 10 standard inverter sizes × 7 standard battery sizes; cheapest config meeting coverage target + roof + budget + backup constraints, alternatives, explicit infeasibility reasons |
| Battery sizing | Backup hours × essential load, depth-of-discharge adjusted; reported as kWh, Ah at 48 V, and equivalent 12 V 185 Ah tubular batteries (48 V strings of 4) |
| Money model | Itemised PKR cost (panels/inverter/battery/installation), self-consumption vs exported surplus at a lower export rate, payback, 25-year saving with tariff escalation + panel degradation + maintenance (nominal PKR) |
| CO₂ avoided | kg/year and tonnes over 25 years at a configurable grid emission factor |
| English + Roman Urdu | Plain-language summary and disclaimer in both, with warnings (roof too small, over budget, oversized vs consumption, long payback) |
| Three interfaces | FastAPI REST API, Streamlit dashboard, argparse CLI with `--json` output |
| Tested & evaluated | 109 automated tests; offline evaluation of the optimizer vs the naive dealer rule of thumb on 200 synthetic households |

## How it works

```mermaid
flowchart LR
    A["Monthly units or<br/>appliance list"] --> B["Consumption +<br/>peak load estimate"]
    C["City peak sun hours<br/>approximate planning value"] --> D["Generation model<br/>panels x watts x PSH x efficiency"]
    B --> E["Configuration optimizer<br/>panels x inverter x battery search"]
    D --> E
    F["Roof, budget,<br/>backup hours, tariff"] --> E
    E --> G["Cheapest feasible system<br/>or best effort + reasons"]
    G --> H["Cost, savings, payback<br/>25-year saving, CO2"]
    H --> I["Explanation<br/>English + Roman Urdu"]
```

### Sizing model

```text
Monthly generation (kWh) = panels × panel watts × peak-sun-hours × 30 days
                           × system efficiency (default 0.78) / 1000
Monthly saving (PKR)     = self-consumed units × tariff
                           + exported surplus units × export rate (default PKR 20)
Payback (years)          = upfront cost / (annual saving − annual maintenance)
Battery nameplate (kWh)  = backup hours × essential load (kW) / depth of discharge (0.80)
```

- **Inverter** must handle ~90% of panel DC capacity and the peak load with 25% headroom (motor starting), chosen from standard sizes (1.5–20 kVA).
- **Peak load** comes from your appliance list, or is estimated as ~3× average load when only monthly units are known (labelled heuristic).
- **Essential backup load** defaults to ~40% of peak load (fans, lights, fridge) unless you specify it.
- **Roof area** assumes 55 sq ft per panel including spacing/access (configurable).

### Worked example

600 units/month in Lahore, 800 sq ft roof, 4 backup hours, PKR 60/unit tariff, 90% coverage target:

| Item | Result |
|---|---|
| System | **4.95 kWp — 9 × 550 W panels**, 5 kVA inverter, 5 kWh battery (~104 Ah at 48 V, 4 × 12 V 185 Ah tubular) |
| Generation | ~568 units/month (**94.6%** of consumption), ~495 sq ft roof |
| Estimated cost | **PKR 751,660** (panels 252,000 + inverter 110,000 + battery 275,000 + installation 114,660) |
| Saving / payback | ~PKR 34,054/month, payback **~1.9 years** at these default prices/tariff |
| 25-year net saving | ~PKR 17.2M nominal (tariff escalation 5%/yr, degradation 0.5%/yr, maintenance 1%/yr — not inflation-adjusted) |
| CO₂ avoided | ~3,065 kg/year (76.6 tonnes over 25 years) |

### City peak-sun-hours (approximate planning values)

| City | Peak sun hours/day | City | Peak sun hours/day |
|---|---|---|---|
| Quetta | 5.6 | Faisalabad | 5.0 |
| Bahawalpur | 5.5 | Lahore | 4.9 |
| Hyderabad | 5.5 | Peshawar | 4.9 |
| Karachi | 5.4 | Islamabad | 4.8 |
| Multan | 5.4 | Rawalpindi | 4.8 |

Annual averages in the range commonly published for Pakistan. Real yield depends on shading, tilt, orientation, dust, smog/fog season and monsoon cloud — treat these as planning values only.

## Quickstart

```bash
git clone https://github.com/httpstalha/ai-solar-panel-sizing-estimator-pakistan.git
cd ai-solar-panel-sizing-estimator-pakistan
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# Tests (plain pytest from the repo root, exactly like CI)
python -m pytest -q

# Regenerate the synthetic household dataset
python scripts/generate_data.py

# API  -> http://localhost:8000/docs
PYTHONPATH=src uvicorn solar_sizing_estimator.api:app --reload

# Streamlit dashboard -> http://localhost:8501
streamlit run app.py

# Or with Docker
docker compose up --build
```

## API

| Endpoint | Description |
|---|---|
| `GET /health` | Status + version |
| `GET /cities` | Cities with approximate peak-sun-hours |
| `GET /appliances` | Appliance defaults (watts, typical hours) |
| `POST /appliance-load` | Monthly units + peak load from an appliance list |
| `POST /estimate` | Straightforward sizing for the target coverage |
| `POST /optimize` | Cheapest configuration meeting coverage/roof/budget/backup |

```bash
curl -X POST http://localhost:8000/optimize -H 'Content-Type: application/json' -d '{
  "monthly_units_kwh": 600, "city": "Lahore", "roof_area_sqft": 800,
  "backup_hours": 4, "tariff_pkr": 60, "target_coverage": 0.9
}'
```

Appliance mode: send `"appliances": [{"appliance": "ceiling_fan", "quantity": 4}, {"appliance": "ac_1_5_ton_inverter", "quantity": 2}]` instead of (or alongside) `monthly_units_kwh`. Invalid input returns HTTP 422 with a clear message.

## CLI

```bash
PYTHONPATH=src python -m solar_sizing_estimator.cli estimate --units 600 --city Lahore --backup-hours 4
PYTHONPATH=src python -m solar_sizing_estimator.cli optimize --units 900 --city Bahawalpur --roof 1000 --budget 1500000
PYTHONPATH=src python -m solar_sizing_estimator.cli cities
PYTHONPATH=src python -m solar_sizing_estimator.cli appliances
# add --json to any subcommand for machine-readable output
```

## Evaluation

`python eval/run_eval.py` compares the optimizer against the naive dealer rule of thumb — *"1 kW per 150 units/month"*, inverter = system size, 1 kWh battery per backup hour, ignoring city sun hours, roof, budget and peak load — on **200 seeded synthetic households** (90% coverage target, same planning-default prices for both, so this measures sizing quality, not prices):

| Metric (mean over 200 synthetic households) | Optimizer | Naive rule of thumb |
|---|---|---|
| Meets ≥90% coverage target | **74.0%** | 27.5% |
| Within budget | **92.0%** | 83.0% |
| Within roof | 100% | 100% |
| Mean coverage | 83.3% | 86.3% |
| Mean cost | PKR 1,134,896 | PKR 890,099 |
| Mean payback | 5.03 years | 2.04 years |

Read honestly: the naive rule is cheaper with a faster payback **because it undersizes** — it misses the coverage target almost three times out of four and blows the budget more often, while the optimizer actually delivers the requested coverage/backup within the stated constraints (fully feasible for 71.5% of households; the rest get an explicit best-effort answer). Numbers describe behaviour on synthetic households at default prices only.

## Project structure

```text
ai-solar-panel-sizing-estimator-pakistan/
├── src/solar_sizing_estimator/
│   ├── config.py      # env-based settings: prices, tariff, efficiency...
│   ├── data.py        # cities (peak sun hours), appliances, synthetic households
│   ├── sizing.py      # core maths: load, generation, battery, cost, savings
│   ├── optimizer.py   # discrete configuration search with constraints
│   ├── advisory.py    # English + Roman Urdu explanations
│   ├── schemas.py     # pydantic request models
│   ├── api.py         # FastAPI app
│   └── cli.py         # argparse CLI
├── app.py             # Streamlit dashboard
├── data/households.csv          # 200 synthetic households (seeded)
├── scripts/generate_data.py     # regenerate the dataset
├── eval/run_eval.py             # optimizer vs naive rule of thumb
└── tests/                       # 109 tests
```

## Tech stack

Python 3.12 · FastAPI · Streamlit · pydantic · pytest · Docker. Core sizing/optimizer: standard library only.

## Configuration

All values have safe defaults; copy `.env.example` to `.env` to override. **Prices are planning defaults, not live market quotes.**

| Variable | Default | Meaning |
|---|---|---|
| `DEFAULT_TARIFF_PKR` | 60 | Effective PKR/unit incl. taxes |
| `EXPORT_RATE_PKR` | 20 | Credit per exported surplus unit (0 = no net metering) |
| `PANEL_WATT` | 550 | Panel wattage |
| `PANEL_PRICE_PKR` | 28000 | Price per panel |
| `INVERTER_PRICE_PER_KVA_PKR` | 22000 | Inverter price per kVA |
| `BATTERY_PRICE_PER_KWH_PKR` | 55000 | Battery price per nameplate kWh |
| `INSTALLATION_FRACTION` | 0.18 | Structure/wiring/labour share of equipment cost |
| `SYSTEM_EFFICIENCY` | 0.78 | Inverter/temperature/dust/wiring losses |
| `AREA_PER_PANEL_SQFT` | 55 | Roof area per panel incl. spacing |
| `CO2_KG_PER_KWH` | 0.45 | Grid emission factor |
| `TARIFF_ESCALATION_PER_YEAR` | 0.05 | For 25-year saving |
| `PANEL_DEGRADATION_PER_YEAR` | 0.005 | For 25-year saving |
| `RANDOM_SEED` | 42 | Synthetic dataset seed |

## Limitations and roadmap

- **Planning estimate only.** No shading/tilt/orientation modelling, no hourly load or generation profiles, no seasonal (winter/summer) split — monthly averages throughout.
- Peak-sun-hours are approximate annual averages; a site survey and a solar-resource tool (PVGIS/NASA POWER) should confirm yield before purchase.
- Prices, tariff slabs, taxes and net-metering rules change; defaults will drift from the market. Battery replacement cost over 25 years is not modelled; savings are nominal PKR, not discounted.
- Peak-load and essential-load heuristics (3× average, 40% of peak) are rough when only monthly units are given — the appliance list is more accurate.
- Roadmap: seasonal generation table per city, tariff-slab bill model (DISCO-wise), battery replacement in lifetime cost, Urdu-script summary option, PDF quote-comparison report.

## Author

**Muhammad Talha Mazhar** — building AI & automation projects with Python in Pakistan. GitHub: [@httpstalha](https://github.com/httpstalha)

MIT License — see [LICENSE](LICENSE).
