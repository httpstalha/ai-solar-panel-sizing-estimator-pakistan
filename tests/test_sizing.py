import pytest

from solar_sizing_estimator.sizing import (
    appliance_load, battery_for_backup, build_estimate, choose_inverter_kva,
    cost_breakdown, estimate_peak_load_kw, estimate_system,
    max_panels_for_roof, monthly_generation_kwh, naive_rule_of_thumb,
    required_panels, roof_area_needed_sqft, savings_and_payback,
)
from tests.profiles import APPLIANCE_LIST, FAMILY_HOME, LARGE_HOME, SMALL_HOME


# ------------------------------------------------------------- load
def test_appliance_load_totals():
    load = appliance_load(APPLIANCE_LIST)
    # fans 4x75x14 + bulbs 8x12x8 + fridge 180x16 + AC 2x1600x8 + tv 90x6 + router 10x24
    expected_daily = (4200 + 768 + 2880 + 25600 + 540 + 240) / 1000
    assert load.daily_units_kwh == pytest.approx(expected_daily)
    assert load.monthly_units_kwh == pytest.approx(expected_daily * 30)
    assert load.peak_load_kw == pytest.approx((300 + 96 + 180 + 3200 + 90 + 10) / 1000)


def test_appliance_load_overrides():
    load = appliance_load([{"appliance": "ceiling_fan", "quantity": 2,
                            "watts": 50, "hours_per_day": 10}])
    assert load.daily_units_kwh == pytest.approx(1.0)


def test_appliance_load_freeform_item():
    load = appliance_load([{"name": "Sewing machine", "watts": 100,
                            "quantity": 3, "hours_per_day": 6}])
    assert load.monthly_units_kwh == pytest.approx(54.0)


@pytest.mark.parametrize("items", [
    [], [{"appliance": "nope"}], [{"name": "x"}],
    [{"appliance": "fridge", "quantity": 0}],
    [{"appliance": "fridge", "hours_per_day": 25}],
    [{"appliance": "fridge", "watts": -5}],
])
def test_appliance_load_invalid(items):
    with pytest.raises(ValueError):
        appliance_load(items)


def test_estimate_peak_load_kw():
    assert estimate_peak_load_kw(720) == pytest.approx(3.0)
    assert estimate_peak_load_kw(100) == 0.5  # floor
    with pytest.raises(ValueError):
        estimate_peak_load_kw(0)


# --------------------------------------------------------- generation
def test_monthly_generation_formula(settings):
    # 10 x 550W x 5 PSH x 30 days x 0.78 / 1000
    assert monthly_generation_kwh(10, 5.0, settings=settings) == pytest.approx(643.5)


def test_monthly_generation_zero_panels():
    assert monthly_generation_kwh(0, 5.0) == 0


@pytest.mark.parametrize("panels,psh", [(-1, 5.0), (5, 0), (5, -1)])
def test_monthly_generation_invalid(panels, psh):
    with pytest.raises(ValueError):
        monthly_generation_kwh(panels, psh)


def test_required_panels_rounds_up():
    panels = required_panels(540, 4.9)
    assert monthly_generation_kwh(panels, 4.9) >= 540
    assert monthly_generation_kwh(panels - 1, 4.9) < 540


def test_sunnier_city_needs_fewer_panels():
    assert required_panels(600, 5.6) < required_panels(600, 4.8)


def test_roof_capacity(settings):
    assert max_panels_for_roof(550, settings) == 10
    assert roof_area_needed_sqft(10, settings) == 550
    with pytest.raises(ValueError):
        max_panels_for_roof(0)


# ---------------------------------------------------------- equipment
@pytest.mark.parametrize("kwp,peak,expected", [
    (3.3, None, 3.0), (4.95, 2.5, 5.0), (1.1, 2.0, 3.0), (11.0, None, 10.0),
])
def test_choose_inverter(kwp, peak, expected):
    assert choose_inverter_kva(kwp, peak) == expected


def test_battery_for_backup():
    battery = battery_for_backup(4, 1.0)
    assert battery["usable_kwh_needed"] == 4.0
    assert battery["nameplate_kwh_needed"] == pytest.approx(5.0)  # /0.8 DoD
    assert battery["battery_kwh"] == 5.0
    assert battery["battery_ah_48v"] == round(5000 / 48)
    assert battery["tubular_12v_185ah_units"] % 4 == 0
    assert battery["meets_backup_need"]


def test_battery_zero_backup():
    battery = battery_for_backup(0, 1.0)
    assert battery["battery_kwh"] == 0


def test_battery_invalid():
    with pytest.raises(ValueError):
        battery_for_backup(-1, 1.0)
    with pytest.raises(ValueError):
        battery_for_backup(4, 0)


def test_cost_breakdown_sums(settings):
    cost = cost_breakdown(10, 5.0, 5.0, settings)
    assert cost.panels_pkr == 280_000
    assert cost.inverter_pkr == 110_000
    assert cost.battery_pkr == 275_000
    assert cost.total_pkr == pytest.approx(
        (cost.panels_pkr + cost.inverter_pkr + cost.battery_pkr) * 1.18)


# ------------------------------------------------------------- savings
def test_savings_self_consumption_and_export(settings):
    result = savings_and_payback(700, 600, 60, 800_000, settings)
    assert result["self_consumed_kwh_month"] == 600
    assert result["exported_kwh_month"] == 100
    assert result["monthly_bill_saving_pkr"] == 600 * 60 + 100 * 20


def test_savings_payback_and_lifetime(settings):
    result = savings_and_payback(540, 600, 60, 750_000, settings)
    assert result["payback_years"] == pytest.approx(
        750_000 / (540 * 60 * 12 - 7_500), abs=0.01)
    assert result["lifetime_net_saving_pkr"] > 0
    assert result["co2_avoided_kg_year"] == round(540 * 12 * 0.45)


def test_savings_higher_tariff_shorter_payback():
    cheap = savings_and_payback(500, 600, 30, 700_000)
    dear = savings_and_payback(500, 600, 70, 700_000)
    assert dear["payback_years"] < cheap["payback_years"]


def test_savings_invalid():
    with pytest.raises(ValueError):
        savings_and_payback(500, 0, 60, 700_000)
    with pytest.raises(ValueError):
        savings_and_payback(500, 600, 0, 700_000)


# ------------------------------------------------------------ estimate
def test_estimate_family_home():
    e = estimate_system(**FAMILY_HOME)
    assert e.coverage_fraction >= 0.9
    assert e.battery["battery_kwh"] > 0
    assert e.cost.total_pkr > 0
    assert e.savings["payback_years"] is not None
    d = e.to_dict()
    assert d["city"] == "Lahore"
    assert "not live market quotes" in d["disclaimer"]
    assert "not a guarantee" in d["peak_sun_hours_basis"]


def test_estimate_from_appliances():
    e = estimate_system(appliances=APPLIANCE_LIST, city="Multan")
    assert e.monthly_units_kwh == pytest.approx(appliance_load(APPLIANCE_LIST).monthly_units_kwh)
    assert e.peak_load_kw == pytest.approx(3.876)


def test_estimate_no_backup_no_battery():
    e = estimate_system(monthly_units_kwh=500, city="Karachi", backup_hours=0)
    assert e.battery["battery_kwh"] == 0


def test_estimate_roof_cap():
    e = estimate_system(monthly_units_kwh=2000, city="Lahore", roof_area_sqft=330)
    assert e.panel_count == 6  # 330 / 55


def test_estimate_budget_warning():
    e = estimate_system(monthly_units_kwh=600, city="Lahore", budget_pkr=100_000)
    assert any("exceeds the budget" in w for w in e.warnings)


@pytest.mark.parametrize("kwargs", [
    {}, {"monthly_units_kwh": -10}, {"monthly_units_kwh": 600, "city": "Nowhere"},
    {"monthly_units_kwh": 600, "target_coverage": 0},
    {"monthly_units_kwh": 600, "backup_hours": 30},
    {"monthly_units_kwh": 600, "roof_area_sqft": -5},
])
def test_estimate_invalid(kwargs):
    with pytest.raises(ValueError):
        estimate_system(**kwargs)


def test_larger_home_bigger_system():
    small = estimate_system(**SMALL_HOME)
    large = estimate_system(**LARGE_HOME)
    assert large.panel_count > small.panel_count
    assert large.cost.total_pkr > small.cost.total_pkr


def test_build_estimate_explicit_config():
    e = build_estimate(panel_count=9, inverter_kva=5.0, battery_kwh=5.0,
                       monthly_units_kwh=600, city="Lahore", backup_hours=4)
    assert e.system_kwp == pytest.approx(4.95)
    assert e.battery["meets_backup_need"]


def test_naive_rule_of_thumb():
    e = naive_rule_of_thumb(600, city="Lahore", backup_hours=4)
    assert e.panel_count == 8  # ceil(600/150 kW / 0.55 kW) = ceil(7.27)
    assert e.battery["battery_kwh"] == 5.0  # crude 1 kWh/hour -> next size
