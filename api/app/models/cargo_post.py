from __future__ import annotations

from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    BigInteger,
    Boolean,
    DateTime,
    Integer,
    Numeric,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import JSON

from app.database import Base


class CargoPost(Base):
    __tablename__ = "cargo_posts"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    tg_message_id: Mapped[int | None] = mapped_column(BigInteger)
    tg_group_name: Mapped[str | None] = mapped_column(String(128))
    tg_sender_id: Mapped[int | None] = mapped_column(BigInteger)
    tg_sender_name: Mapped[str | None] = mapped_column(String(256))
    original_text: Mapped[str | None] = mapped_column(Text)
    posted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    origin_raw: Mapped[str | None] = mapped_column(String(256))
    origin_region: Mapped[str | None] = mapped_column(String(128))
    dest_raw: Mapped[str | None] = mapped_column(String(256))
    dest_region: Mapped[str | None] = mapped_column(String(128))
    dest_country: Mapped[str | None] = mapped_column(String(128))
    cargo_type: Mapped[str | None] = mapped_column(String(128))
    cargo_weight_kg: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    cargo_volume_m3: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    truck_type: Mapped[str | None] = mapped_column(String(64))
    truck_tonnage: Mapped[Decimal | None] = mapped_column(Numeric(6, 2))
    pickup_date: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True))
    delivery_date: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True))
    contact_phone: Mapped[str | None] = mapped_column(String(32))
    contact_name: Mapped[str | None] = mapped_column(String(256))
    price_raw: Mapped[str | None] = mapped_column(Text)
    price_usd: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    parse_confidence: Mapped[Decimal | None] = mapped_column(Numeric(3, 2))
    parsed_fields: Mapped[dict | None] = mapped_column(JSON)
    parse_error: Mapped[str | None] = mapped_column(Text)
    collected_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True))
    is_active: Mapped[bool | None] = mapped_column(Boolean)

    # search_vector is a PostgreSQL GENERATED TSVECTOR column.
    # Managed by DB migration, not SQLAlchemy DDL. Mapped as Text for ORM compat.
    search_vector = mapped_column(Text, nullable=True)
