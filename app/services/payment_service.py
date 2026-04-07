from sqlalchemy import update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.models import OutboxEvent, Payment, PaymentStatus, WebhookStatus
from app.schemas.payment import PaymentCreate


class IdempotencyCollisionError(Exception):
    pass


async def create_payment_logic(
    payment_in: PaymentCreate, idempotency_key: str, db: AsyncSession
) -> Payment:

    payment_values = {
        "amount": payment_in.amount,
        "currency": payment_in.currency.value,
        "description": payment_in.description,
        "metadata_": payment_in.metadata,
        "idempotency_key": idempotency_key,
        "webhook_url": str(payment_in.webhook_url),
        "status": PaymentStatus.pending,
        "webhook_status": WebhookStatus.pending,
    }

    stmt = insert(Payment).values(**payment_values)
    stmt = stmt.on_conflict_do_update(
        index_elements=["idempotency_key"],
        set_={"idempotency_key": stmt.excluded.idempotency_key},
    ).returning(Payment)

    result = await db.execute(stmt)
    payment = result.scalar_one()

    if (
        payment.amount != payment_in.amount
        or payment.currency != payment_in.currency.value
    ):
        raise IdempotencyCollisionError(
            "Idempotency key collision with different payload"
        )

    if payment.webhook_status != WebhookStatus.delivered:
        outbox_event = OutboxEvent(
            event_type="payments.new",
            payload={"payment_id": payment.id, "webhook_url": payment.webhook_url},
        )
        db.add(outbox_event)

    await db.commit()

    return payment


async def process_payment_status(
    payment_id: int, simulated_status: PaymentStatus, db: AsyncSession
) -> Payment | None:
    stmt = (
        update(Payment)
        .where(Payment.id == payment_id, Payment.status == PaymentStatus.pending)
        .values(status=simulated_status)
        .returning(Payment)
    )
    result = await db.execute(stmt)
    payment = result.scalar_one_or_none()
    await db.commit()

    if not payment:
        payment = await db.get(Payment, payment_id)

    return payment


async def update_webhook_status(
    payment_id: int, new_status: WebhookStatus, db: AsyncSession
):
    stmt = (
        update(Payment)
        .where(Payment.id == payment_id)
        .values(webhook_status=new_status)
    )
    await db.execute(stmt)
    await db.commit()
