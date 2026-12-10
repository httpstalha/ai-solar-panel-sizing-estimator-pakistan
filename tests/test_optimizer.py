import pytest

from solar_sizing_estimator.optimizer import optimize_system
from solar_sizing_estimator.sizing import estimate_system
from tests.profiles import APPLIANCE_LIST, FAMILY_HOME, SMALL_BUSINESS


def test_optimizer_feasible_family_home():
    result = optimize_system(**FAMILY_HOME)
    assert result.feasible
    assert result.estimate.coverage_fraction >= 0.9
    assert result.estimate.roof_area_needed_sqft <= FAMILY_HOME["roof_area_sqft"]
    assert result.configurations_evaluated > 50
    assert result.reasons == []


def test_optimizer_cheapest_meeting_target():
    result = optimize_system(**FAMILY_HOME)
    # One panel fewer (with any inverter/battery) cannot meet the target
    # more cheaply: the plain estimate is an upper bound on cost.
    plain = estimate_system(**FAMILY_HOME)
    assert result.estimate.cost.total_pkr <= plain.cost.total_pkr


def test_optimizer_respects_budget_when_feasible():
    result = optimize_system(monthly_units_kwh=400, city="Karachi",
                             budget_pkr=900_000, backup_hours=2)
    assert result.feasible
    assert result.estimate.cost.total_pkr <= 900_000


def test_optimizer_infeasible_budget_best_effort():
    result = optimize_system(monthly_units_kwh=600, city="Lahore",
                             budget_pkr=350_000, backup_hours=0)
    assert not result.feasible
    assert result.reasons
    assert result.estimate.cost.total_pkr <= 350_000  # best within budget
    assert result.estimate.coverage_fraction < 0.9


def test_optimizer_nothing_affordable_shows_cheapest():
    result = optimize_system(monthly_units_kwh=1500, city="Lahore",
                             budget_pkr=400_000, backup_hours=4)
    assert not result.feasible
    assert any("smallest configuration" in r for r in result.reasons)
    assert result.estimate.panel_count == 1  # cheapest, not the biggest


def test_optimizer_infeasible_roof():
    result = optimize_system(monthly_units_kwh=2000, city="Islamabad",
                             roof_area_sqft=275)  # max 5 panels
    assert not result.feasible
    assert result.estimate.panel_count <= 5
    assert any("Roof" in r for r in result.reasons)


def test_optimizer_no_backup_no_battery():
    result = optimize_system(monthly_units_kwh=500, city="Quetta", backup_hours=0)
    assert result.feasible
    assert result.estimate.battery["battery_kwh"] == 0


def test_optimizer_battery_meets_backup_need():
    result = optimize_system(monthly_units_kwh=600, city="Lahore",
                             backup_hours=6, backup_load_kw=1.5)
    assert result.estimate.battery["battery_kwh"] >= 6 * 1.5 / 0.8
    assert result.estimate.battery["meets_backup_need"]


def test_optimizer_from_appliances():
    result = optimize_system(appliances=APPLIANCE_LIST, city="Multan",
                             roof_area_sqft=1200, backup_hours=3)
    assert result.estimate.monthly_units_kwh > 900
    assert result.estimate.inverter_kva >= result.estimate.peak_load_kw


def test_optimizer_small_business():
    result = optimize_system(**SMALL_BUSINESS)
    assert result.feasible
    assert result.estimate.coverage_fraction >= 0.9


def test_optimizer_alternatives_distinct():
    result = optimize_system(**FAMILY_HOME)
    panels = [a["panel_count"] for a in result.alternatives]
    assert len(panels) == len(set(panels))
    assert result.estimate.panel_count not in panels
    assert all(a["coverage_percent"] >= 90 for a in result.alternatives)


def test_optimizer_higher_target_costs_more():
    low = optimize_system(monthly_units_kwh=600, city="Lahore", target_coverage=0.5)
    high = optimize_system(monthly_units_kwh=600, city="Lahore", target_coverage=1.0)
    assert high.estimate.cost.total_pkr > low.estimate.cost.total_pkr
    assert high.estimate.panel_count > low.estimate.panel_count


def test_optimizer_to_dict_shape():
    payload = optimize_system(**FAMILY_HOME).to_dict()
    assert payload["feasible"] is True
    assert payload["target_coverage_percent"] == 90.0
    assert payload["recommendation"]["panel_count"] > 0


@pytest.mark.parametrize("kwargs", [
    {"monthly_units_kwh": 600, "target_coverage": 2},
    {"monthly_units_kwh": 600, "backup_hours": -1},
    {"monthly_units_kwh": 600, "budget_pkr": 0},
    {"monthly_units_kwh": 600, "roof_area_sqft": 0},
    {"monthly_units_kwh": 600, "tariff_pkr": -5},
    {},
])
def test_optimizer_invalid(kwargs):
    with pytest.raises(ValueError):
        optimize_system(**kwargs)
