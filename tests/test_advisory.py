from solar_sizing_estimator.advisory import explain, explain_en, explain_roman_urdu
from solar_sizing_estimator.optimizer import optimize_system
from solar_sizing_estimator.sizing import estimate_system
from tests.profiles import FAMILY_HOME


def test_explain_english_contents():
    result = explain_en(estimate_system(**FAMILY_HOME))
    assert result["language"] == "en"
    assert "Lahore" in result["summary"]
    assert "payback" in result["summary"].lower()
    assert "CO2" in result["summary"]
    assert "site survey" in result["disclaimer"]


def test_explain_roman_urdu_contents():
    result = explain_roman_urdu(estimate_system(**FAMILY_HOME))
    assert result["language"] == "roman_urdu"
    assert "mahina" in result["summary"]
    assert "bachat" in result["summary"]
    assert "site survey" in result["disclaimer"]


def test_explain_no_battery_note():
    e = estimate_system(monthly_units_kwh=500, city="Karachi", backup_hours=0)
    assert "load shedding" in explain_en(e)["summary"]
    assert "load shedding" in explain_roman_urdu(e)["summary"]


def test_explain_battery_note():
    e = estimate_system(**FAMILY_HOME)
    assert "Battery:" in explain_en(e)["summary"]
    assert "tubular" in explain_roman_urdu(e)["summary"]


def test_explain_infeasible_note():
    result = optimize_system(monthly_units_kwh=2000, city="Islamabad",
                             roof_area_sqft=275)
    explanation = explain(result.estimate, result.feasible, result.reasons)
    assert "best-effort" in explanation["english"]["summary"]
    assert "behtareen" in explanation["roman_urdu"]["summary"]


def test_explain_both_languages():
    explanation = explain(estimate_system(**FAMILY_HOME))
    assert set(explanation) == {"english", "roman_urdu"}
