import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.future import select

from app.db.models import OutboxEvent


@pytest.mark.asyncio
async def test_idempotency_conflict(async_client: AsyncClient):
    headers = {"X-API-Key": "test", "Idempotency-Key": "conflict-key-1"}

    payload_1 = {
        "amount": 100.00,
        "currency": "RUB",
        "webhook_url": "https://example.com",
    }

    payload_2 = {
        "amount": 5000.00,
        "currency": "RUB",
        "webhook_url": "https://example.com",
    }

    res1 = await async_client.post("/api/v1/payments", json=payload_1, headers=headers)
    assert res1.status_code == 202

    res2 = await async_client.post("/api/v1/payments", json=payload_2, headers=headers)
    assert res2.status_code == 409
    assert "Idempotency key collision" in res2.json()["detail"]


@pytest.mark.asyncio
async def test_outbox_event_created(
    async_client: AsyncClient, db_session: AsyncSession
):
    headers = {"X-API-Key": "test", "Idempotency-Key": "outbox-key-1"}
    payload = {
        "amount": 250.00,
        "currency": "USD",
        "webhook_url": "https://example.com/hook",
    }

    res = await async_client.post("/api/v1/payments", json=payload, headers=headers)
    assert res.status_code == 202
    payment_id = res.json()["id"]

    stmt = select(OutboxEvent).where(
        OutboxEvent.payload["payment_id"].astext == str(payment_id)
    )
    events = (await db_session.execute(stmt)).scalars().all()

    assert len(events) == 1
    assert events[0].event_type == "payments.new"
    assert events[0].status.value == "pending"
