"""Pydantic request/response schemas for the FastAPI layer."""

from __future__ import annotations

from pydantic import BaseModel, Field


class ApplianceItem(BaseModel):
    appliance: str | None = Field(
        default=None, description="Key from GET /appliances, e.g. 'ceiling_fan'")
    name: str | None = Field(default=None, description="Free-form name (with watts)")
    quantity: int = Field(default=1, ge=1)
    watts: float | None = Field(default=None, gt=0)
    hours_per_day: float | None = Field(default=None, ge=0, le=24)


class EstimateRequest(BaseModel):
    monthly_units_kwh: float | None = Field(
        default=None, gt=0, description="Monthly consumption in units (kWh)")
    appliances: list[ApplianceItem] | None = None
    city: str = "Lahore"
    roof_area_sqft: float | None = Field(default=None, gt=0)
    budget_pkr: float | None = Field(default=None, gt=0)
    backup_hours: float = Field(default=0.0, ge=0, le=24)
    backup_load_kw: float | None = Field(default=None, gt=0)
    tariff_pkr: float | None = Field(
        default=None, gt=0, description="Effective PKR per unit incl. taxes")
    target_coverage: float = Field(default=0.9, gt=0, le=1.5)
    panel_watt: int | None = Field(default=None, gt=0)

    def as_kwargs(self) -> dict:
        data = self.model_dump()
        if data["appliances"]:
            data["appliances"] = [a for a in data["appliances"]]
        return data


class ApplianceLoadRequest(BaseModel):
    appliances: list[ApplianceItem] = Field(min_length=1)
