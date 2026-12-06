from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class Property(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False, extra="forbid")

    property_id: str
    source: str
    listing_id: str | None = None
    url: str | None = None
    title: str | None = None
    city: str | None = None
    locality: str | None = None
    sub_locality: str | None = None
    project: str | None = None
    property_type: str | None = None
    transaction_type: str | None = None
    bhk: int | None = Field(default=None, ge=0)
    bathrooms: int | None = Field(default=None, ge=0)
    price_inr: float | None = Field(default=None, gt=0)
    price_basis: str | None = None
    original_price: str | None = None
    reported_ppsf: float | None = Field(default=None, gt=0)
    calculated_ppsf: float | None = Field(default=None, gt=0)
    original_area: float | None = None
    original_area_unit: str | None = None
    area_sqft: float | None = Field(default=None, gt=0)
    area_definition: str | None = None
    reported_area_definition: str | None = None
    carpet_sqft: float | None = Field(default=None, gt=0)
    built_up_sqft: float | None = Field(default=None, gt=0)
    super_built_up_sqft: float | None = Field(default=None, gt=0)
    floor: int | None = None
    total_floors: int | None = Field(default=None, ge=0)
    property_age: str | None = None
    furnishing: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    coordinate_precision: str | None = None
    published_at: datetime | None = None
    updated_at: datetime | None = None
    collected_at: datetime
    listing_status: str | None = None
    verification_status: str | None = None
    geography: str = "unknown"
    in_scope: bool = False
    flags: list[str] = Field(default_factory=list)
