from pathlib import Path
from typing import Literal

import yaml
from pydantic import BaseModel, Field

SOURCES = ("housing", "squareyards", "magicbricks", "99acres", "nobroker", "dda")


class Settings(BaseModel):
    city: str = "New Delhi"
    locality: str = "Sheikh Sarai"
    phases: list[str] = ["Phase I", "Phase II"]
    transaction: Literal["sale", "rent"] = "sale"
    bhk: list[int] = []
    property_types: list[str] = []
    sources: list[Literal["housing", "squareyards", "magicbricks", "99acres", "nobroker", "dda"]] = list(SOURCES[:-1])
    limit: int = Field(default=100, ge=1, le=100)
    price_deviation: float = Field(default=0.10, ge=0)
    minimum_area: float = Field(default=150, gt=0)
    maximum_area: float = Field(default=15000, gt=0)
    duplicate_threshold: float = Field(default=0.75, ge=0, le=1)
    coordinate_repeat_min: int = Field(default=3, ge=2)
    freshness_days: int = Field(default=90, ge=1)
    iqr_factor: float = Field(default=1.5, gt=0)
    mad_z: float = Field(default=3.5, gt=0)
    outlier_min_samples: int = Field(default=8, ge=4)
    ranking_min_samples: int = Field(default=20, ge=1)
    score_weights: dict[str, float] = Field(default_factory=lambda: {
        "completeness": 4, "price_consistency": 2, "geography": 2,
        "coordinates": 1, "freshness": 1,
    })

    @classmethod
    def load(cls, path: str = "config.yaml", **overrides):
        values = yaml.safe_load(Path(path).read_text()) or {}
        return cls.model_validate(values | {k: v for k, v in overrides.items() if v is not None})
