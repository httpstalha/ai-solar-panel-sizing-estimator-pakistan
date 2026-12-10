import json

from solar_sizing_estimator.cli import main


def test_cli_estimate(capsys):
    assert main(["estimate", "--units", "600", "--city", "Lahore",
                 "--backup-hours", "4"]) == 0
    out = capsys.readouterr().out
    assert "kWp" in out
    assert "Roman Urdu:" in out
    assert "Disclaimer:" in out


def test_cli_estimate_json(capsys):
    assert main(["estimate", "--units", "600", "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["panel_count"] > 0
    assert "explanation" in payload


def test_cli_optimize(capsys):
    assert main(["optimize", "--units", "900", "--city", "Bahawalpur",
                 "--roof", "1000", "--budget", "1500000"]) == 0
    assert "Feasible: True" in capsys.readouterr().out


def test_cli_optimize_json(capsys):
    assert main(["optimize", "--units", "600", "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert payload["recommendation"]["total_cost_pkr"] > 0


def test_cli_cities(capsys):
    assert main(["cities"]) == 0
    out = capsys.readouterr().out
    assert "Bahawalpur" in out and "peak sun hours" in out


def test_cli_appliances(capsys):
    assert main(["appliances", "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert any(a["key"] == "fridge" for a in payload["appliances"])


def test_cli_unknown_city_error(capsys):
    assert main(["estimate", "--units", "600", "--city", "Nowhere"]) == 2
    assert "Error:" in capsys.readouterr().err
