from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel


class SavedSearchCreate(BaseModel):
    name: str
    filters: dict[str, Any]


class SavedSearchOut(BaseModel):
    id: int
    name: str
    filters: dict[str, Any]
    created_at: datetime

    model_config = {"from_attributes": True}
