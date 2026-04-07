import enum
from datetime import datetime

from sqlalchemy import Column, DateTime, Enum, Integer, Numeric, String, func
from sqlalchemy.dialects.postgresql import JSONB

from app.db.database import Base  # Импорт Base из database.py!


class PaymentStatus(str, enum.Enum):
    pending = "pending"
    succeeded = "succeeded"
    failed = "failed"


class WebhookStatus(str, enum.Enum):
    pending = "pending"
    delivered = "delivered"
    failed = "failed"


class OutboxStatus(str, enum.Enum):
    pending = "pending"
    processed = "processed"


class Payment(Base):
    __tablename__ = "payments"

    id = Column(Integer, primary_key=True, autoincrement=True)
    amount = Column(Numeric(10, 2), nullable=False)
    currency = Column(String(3), nullable=False)
    description = Column(String, nullable=True)
    metadata_ = Column("metadata", JSONB, nullable=True)
    status = Column(Enum(PaymentStatus), default=PaymentStatus.pending, nullable=False)

    idempotency_key = Column(String, unique=True, index=True, nullable=False)
    webhook_url = Column(String, nullable=False)
    webhook_status = Column(
        Enum(WebhookStatus), default=WebhookStatus.pending, nullable=False
    )

    created_at = Column(DateTime(timezone=True), server_default=func.now())
    updated_at = Column(DateTime(timezone=True), onupdate=func.now())


class OutboxEvent(Base):
    __tablename__ = "outbox_events"

    id = Column(Integer, primary_key=True, autoincrement=True)
    event_type = Column(String, nullable=False)
    payload = Column(JSONB, nullable=False)
    status = Column(Enum(OutboxStatus), default=OutboxStatus.pending, index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
