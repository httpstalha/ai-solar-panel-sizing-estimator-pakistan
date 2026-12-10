"""Reference data: Pakistani cities, common appliances, synthetic households.

Peak-sun-hours below are *approximate annual-average planning values*
for each city, in the range commonly published for Pakistan. They are
NOT a guarantee of generation at any specific roof - shading, tilt,
orientation, dust and season all move the real number. A site survey
and a proper solar-resource tool (e.g. PVGIS/NASA POWER) should be used
before purchase.

The household dataset is synthetic and seeded: it imitates the shape of
the sizing problem so the optimizer can be evaluated offline. It is not
survey data.
"""

from __future__ import annotations

import random
from dataclasses import dataclass


@dataclass(frozen=True)
class CityProfile:
    name: str
    province: str
    peak_sun_hours: float  # approximate annual average, planning value
    note: str


CITY_PROFILES: dict[str, CityProfile] = {
    "Karachi": CityProfile("Karachi", "Sindh", 5.4, "Coastal, high irradiation, humidity/dust losses."),
    "Lahore": CityProfile("Lahore", "Punjab", 4.9, "Winter smog/fog reduces winter yield."),
    "Islamabad": CityProfile("Islamabad", "ICT", 4.8, "Monsoon cloud in Jul-Aug."),
    "Rawalpindi": CityProfile("Rawalpindi", "Punjab", 4.8, "Similar resource to Islamabad."),
    "Bahawalpur": CityProfile("Bahawalpur", "Punjab", 5.5, "Hot, dry, strong solar resource."),
    "Multan": CityProfile("Multan", "Punjab", 5.4, "Hot and dusty; cleaning matters."),
    "Faisalabad": CityProfile("Faisalabad", "Punjab", 5.0, "Industrial dust, winter fog."),
    "Peshawar": CityProfile("Peshawar", "Khyber Pakhtunkhwa", 4.9, "Valley haze in winter."),
    "Quetta": CityProfile("Quetta", "Balochistan", 5.6, "High altitude, clear skies, cold winters."),
    "Hyderabad": CityProfile("Hyderabad", "Sindh", 5.5, "Hot, strong resource, dust."),
}

DEFAULT_CITY = "Lahore"


def get_city(name: str | None) -> CityProfile:
    """Look up a city case-insensitively; raise ValueError if unknown."""
    if not name:
        return CITY_PROFILES[DEFAULT_CITY]
    for key, profile in CITY_PROFILES.items():
        if key.lower() == str(name).strip().lower():
            return profile
    known = ", ".join(sorted(CITY_PROFILES))
    raise ValueError(f"Unknown city {name!r}. Known cities: {known}")


def list_cities() -> list[dict]:
    return [
        {
            "name": p.name,
            "province": p.province,
            "peak_sun_hours": p.peak_sun_hours,
            "note": p.note,
            "peak_sun_hours_basis": "approximate annual-average planning value, not a guarantee",
        }
        for p in sorted(CITY_PROFILES.values(), key=lambda p: p.name)
    ]


@dataclass(frozen=True)
class Appliance:
    name: str
    watts: float
    typical_hours_per_day: float
    note: str = ""


# Typical running watts for common Pakistani household appliances.
# Inverter ACs and fridges vary a lot with settings; these are planning
# defaults the user can override per item.
APPLIANCES: dict[str, Appliance] = {
    "led_bulb": Appliance("LED bulb", 12, 8),
    "ceiling_fan": Appliance("Ceiling fan", 75, 14),
    "pedestal_fan": Appliance("Pedestal fan", 60, 10),
    "fridge": Appliance("Refrigerator", 180, 16, "Compressor cycles; effective hours."),
    "deep_freezer": Appliance("Deep freezer", 250, 14, "Compressor cycles; effective hours."),
    "ac_1_ton_inverter": Appliance("AC 1 ton (inverter)", 1100, 8),
    "ac_1_5_ton_inverter": Appliance("AC 1.5 ton (inverter)", 1600, 8),
    "ac_1_5_ton_non_inverter": Appliance("AC 1.5 ton (non-inverter)", 2200, 8),
    "tv_led": Appliance("LED TV", 90, 6),
    "washing_machine": Appliance("Washing machine", 500, 1),
    "water_pump": Appliance("Water pump / motor", 750, 1.5),
    "iron": Appliance("Iron", 1000, 0.5),
    "microwave": Appliance("Microwave oven", 1200, 0.4),
    "geyser_electric": Appliance("Electric geyser", 2000, 2),
    "laptop": Appliance("Laptop", 65, 8),
    "desktop_pc": Appliance("Desktop PC", 250, 6),
    "router": Appliance("Wi-Fi router", 10, 24),
    "air_cooler": Appliance("Room air cooler", 200, 10),
}


def get_appliance(key: str) -> Appliance:
    normalised = str(key).strip().lower().replace(" ", "_").replace("-", "_")
    if normalised in APPLIANCES:
        return APPLIANCES[normalised]
    known = ", ".join(sorted(APPLIANCES))
    raise ValueError(f"Unknown appliance {key!r}. Known appliances: {known}")


def list_appliances() -> list[dict]:
    return [
        {
            "key": key,
            "name": a.name,
            "watts": a.watts,
            "typical_hours_per_day": a.typical_hours_per_day,
            "note": a.note,
        }
        for key, a in sorted(APPLIANCES.items())
    ]


def generate_households(count: int = 200, seed: int = 42) -> list[dict]:
    """Seeded synthetic households for offline evaluation/demo.

    Monthly units span small flats to large homes/small businesses;
    roof, budget and backup needs are correlated loosely with usage.
    Synthetic only - not survey data.
    """
    if count <= 0:
        raise ValueError("count must be positive")
    rng = random.Random(seed)
    cities = sorted(CITY_PROFILES)
    rows: list[dict] = []
    for i in range(count):
        units = round(rng.choice([
            rng.uniform(120, 350),    # small home
            rng.uniform(300, 700),    # typical family home
            rng.uniform(650, 1300),   # large home / AC heavy
            rng.uniform(1200, 2800),  # small business
        ]))
        roof = round(max(200.0, units * rng.uniform(0.9, 2.2)))
        budget = round(units * rng.uniform(900, 2600), -3)
        backup = rng.choice([0, 0, 2, 3, 4, 6, 8])
        tariff = round(rng.uniform(38, 78), 1)
        city = rng.choice(cities)
        rows.append({
            "household_id": f"HH-{i + 1:04d}",
            "city": city,
            "monthly_units_kwh": units,
            "roof_area_sqft": roof,
            "budget_pkr": budget,
            "backup_hours": backup,
            "tariff_pkr_per_unit": tariff,
        })
    return rows
