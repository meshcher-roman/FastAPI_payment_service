import enum
from datetime import datetime
from decimal import Decimal
from typing import Any, Dict, Optional

from pydantic import BaseModel, ConfigDict, Field, HttpUrl

from app.db.models import PaymentStatus


class Currency(str, enum.Enum):
    RUB = "RUB"
    USD = "USD"
    EUR = "EUR"


class PaymentCreate(BaseModel):
    amount: Decimal = Field(
        ..., gt=0, decimal_places=2, description="Сумма платежа (должна быть больше 0)"
    )
    currency: Currency = Field(..., description="Валюта (RUB, USD, EUR)")
    description: Optional[str] = Field(
        None, max_length=500, description="Описание платежа"
    )

    metadata: Optional[Dict[str, Any]] = Field(
        None, description="Дополнительная информация в формате JSON"
    )

    webhook_url: HttpUrl = Field(
        ..., description="URL для получения Webhook уведомления"
    )


class PaymentResponse(BaseModel):
    id: int
    amount: Decimal
    currency: Currency
    description: Optional[str]

    metadata: Optional[Dict[str, Any]] = Field(None, validation_alias="metadata_")

    status: PaymentStatus
    idempotency_key: str

    webhook_url: str

    created_at: datetime
    updated_at: Optional[datetime] = None

    model_config = ConfigDict(from_attributes=True, populate_by_name=True)
