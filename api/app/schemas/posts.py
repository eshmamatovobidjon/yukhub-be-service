from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class SortOption(str, Enum):
    posted_at_desc = "posted_at_desc"
    posted_at_asc = "posted_at_asc"
    price_asc = "price_asc"
    price_desc = "price_desc"
    weight_desc = "weight_desc"


class PostsQuery(BaseModel):
    search: Optional[str] = None
    origin_region: Optional[str] = None  # comma-separated
    dest_region: Optional[str] = None
    cargo_type: Optional[str] = None
    truck_type: Optional[str] = None
    date_from: Optional[str] = None  # YYYY-MM-DD
    date_to: Optional[str] = None
    weight_min: Optional[float] = None
    weight_max: Optional[float] = None
    price_min: Optional[float] = None
    price_max: Optional[float] = None
    has_phone: Optional[bool] = None
    sort: SortOption = SortOption.posted_at_desc
    page: int = Field(1, ge=1)
    page_size: int = Field(30, ge=10, le=100)


class CargoPostOut(BaseModel):
    id: int
    tg_message_id: Optional[int] = None
    tg_group_name: Optional[str] = None
    original_text: Optional[str] = None
    posted_at: Optional[datetime] = None
    origin_raw: Optional[str] = None
    origin_region: Optional[str] = None
    dest_raw: Optional[str] = None
    dest_region: Optional[str] = None
    dest_country: Optional[str] = None
    cargo_type: Optional[str] = None
    cargo_weight_kg: Optional[float] = None
    cargo_volume_m3: Optional[float] = None
    truck_type: Optional[str] = None
    truck_tonnage: Optional[float] = None
    pickup_date: Optional[datetime] = None
    contact_phone: Optional[str] = None
    contact_name: Optional[str] = None
    price_raw: Optional[str] = None
    price_usd: Optional[float] = None
    parse_confidence: Optional[float] = None

    model_config = {"from_attributes": True}


class PostsPage(BaseModel):
    items: list[CargoPostOut]
    total: int
    page: int
    page_size: int
    has_next: bool
