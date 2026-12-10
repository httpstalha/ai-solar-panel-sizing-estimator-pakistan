import pytest

from solar_sizing_estimator.data import (
    CITY_PROFILES, generate_households, get_appliance, get_city,
    list_appliances, list_cities,
)

EXPECTED_CITIES = {"Karachi", "Lahore", "Islamabad", "Bahawalpur", "Multan",
                   "Faisalabad", "Peshawar", "Quetta", "Hyderabad", "Rawalpindi"}


def test_all_required_cities_present():
    assert EXPECTED_CITIES <= set(CITY_PROFILES)


@pytest.mark.parametrize("city", sorted(EXPECTED_CITIES))
def test_peak_sun_hours_plausible(city):
    assert 4.0 <= CITY_PROFILES[city].peak_sun_hours <= 6.5


def test_get_city_case_insensitive():
    assert get_city("lahore").name == "Lahore"
    assert get_city(" BAHAWALPUR ").name == "Bahawalpur"


def test_get_city_default():
    assert get_city(None).name == "Lahore"


def test_get_city_unknown_raises():
    with pytest.raises(ValueError, match="Unknown city"):
        get_city("Atlantis")


def test_list_cities_labelled_approximate():
    rows = list_cities()
    assert len(rows) == len(CITY_PROFILES)
    assert all("not a guarantee" in r["peak_sun_hours_basis"] for r in rows)


def test_get_appliance_and_aliases():
    assert get_appliance("ceiling_fan").watts == 75
    assert get_appliance("Ceiling Fan").watts == 75


def test_get_appliance_unknown_raises():
    with pytest.raises(ValueError, match="Unknown appliance"):
        get_appliance("jacuzzi")


def test_list_appliances_positive_watts():
    rows = list_appliances()
    assert len(rows) >= 15
    assert all(r["watts"] > 0 for r in rows)


def test_generate_households_deterministic():
    assert generate_households(20, seed=7) == generate_households(20, seed=7)
    assert generate_households(20, seed=7) != generate_households(20, seed=8)


def test_generate_households_shape():
    rows = generate_households(50, seed=42)
    assert len(rows) == 50
    for row in rows:
        assert row["city"] in CITY_PROFILES
        assert row["monthly_units_kwh"] > 0
        assert row["roof_area_sqft"] > 0
        assert row["budget_pkr"] > 0


def test_generate_households_rejects_zero():
    with pytest.raises(ValueError):
        generate_households(0)
