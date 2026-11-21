
from sqlalchemy import (
    Column,
    String,
    Float,
    Numeric,
    Text,
    DateTime,
    func
)

from app.database import Base


class SKUFitProfile(Base):
    __tablename__ = "sku_fit_profiles"

    sku_id = Column(
        String(32),
        primary_key=True,
        index=True
    )

    product_name = Column(
        String(255),
        nullable=False
    )

    category = Column(
        String(64),
        nullable=False
    )

    price = Column(
        Numeric(10, 2),
        nullable=False
    )

    unit_cost = Column(
        Numeric(10, 2),
        nullable=False
    )

    sizing_skew = Column(
        Float,
        default=0.0,
        nullable=False
    )

    fit_variance = Column(
        Float,
        default=0.0,
        nullable=False
    )

    base_return_rate = Column(
        Float,
        default=0.15,
        nullable=False
    )

    top_fit_note = Column(
        Text,
        nullable=True
    )

    updated_at = Column(
    DateTime(timezone=True),
    server_default=func.current_timestamp(),
    onupdate=func.current_timestamp(),
    nullable=False,
)

    def __repr__(self):
        return (
            f"SKUFitProfile("
            f"sku_id={self.sku_id}, "
            f"product_name={self.product_name})"
        )
