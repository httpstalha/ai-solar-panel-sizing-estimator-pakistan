"""FastAPI application.

Run locally:
    PYTHONPATH=src uvicorn solar_sizing_estimator.api:app --reload

Planning estimates only: prices are configurable defaults, not live
market quotes, and peak-sun-hours are approximate planning values.
"""

from __future__ import annotations

from fastapi import FastAPI, HTTPException

from . import __version__
from .advisory import explain
from .data import list_appliances, list_cities
from .optimizer import optimize_system
from .schemas import ApplianceLoadRequest, EstimateRequest
from .sizing import appliance_load, estimate_system

app = FastAPI(
    title="AI Solar Panel Sizing Estimator - Pakistan",
    description=(
        "Offline rooftop-solar sizing for Pakistani homes and small "
        "businesses: panels, inverter, battery, generation, bill "
        "savings, payback, CO2, with a discrete configuration "
        "optimizer and English + Roman Urdu explanations. Planning "
        "estimates only - not market quotes; get a site survey."
    ),
    version=__version__,
)


@app.get("/health")
def health() -> dict:
    return {"status": "ok", "version": __version__, "data": "planning defaults"}


@app.get("/cities")
def cities() -> list[dict]:
    return list_cities()


@app.get("/appliances")
def appliances() -> list[dict]:
    return list_appliances()


@app.post("/appliance-load")
def appliance_load_endpoint(request: ApplianceLoadRequest) -> dict:
    try:
        return appliance_load([a.model_dump() for a in request.appliances]).to_dict()
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc


@app.post("/estimate")
def estimate(request: EstimateRequest) -> dict:
    try:
        result = estimate_system(**request.as_kwargs())
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return {**result.to_dict(), "explanation": explain(result)}


@app.post("/optimize")
def optimize(request: EstimateRequest) -> dict:
    try:
        result = optimize_system(**request.as_kwargs())
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    payload = result.to_dict()
    payload["explanation"] = explain(result.estimate, result.feasible, result.reasons)
    return payload
