import asyncio
import logging
import random

import httpx
from faststream import FastStream
from faststream.rabbit import RabbitBroker, RabbitQueue
from pydantic import BaseModel

from app.core.config import settings
from app.db.database import AsyncSessionLocal
from app.db.models import PaymentStatus, WebhookStatus
from app.services.payment_service import process_payment_status, update_webhook_status

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

broker = RabbitBroker(settings.RABBITMQ_URL)
app = FastStream(broker)
http_client = httpx.AsyncClient(timeout=5.0)

main_queue = RabbitQueue("payments.new")
dlq_queue = RabbitQueue("payments.dlq")
retry_2s = RabbitQueue(
    "payments.retry.2s",
    arguments={
        "x-message-ttl": 2000,
        "x-dead-letter-exchange": "",
        "x-dead-letter-routing-key": "payments.new",
    },
)
retry_4s = RabbitQueue(
    "payments.retry.4s",
    arguments={
        "x-message-ttl": 4000,
        "x-dead-letter-exchange": "",
        "x-dead-letter-routing-key": "payments.new",
    },
)


@app.on_startup
async def startup():
    await broker.declare_queue(retry_2s)
    await broker.declare_queue(retry_4s)
    await broker.declare_queue(dlq_queue)


@app.on_shutdown
async def shutdown():
    await http_client.aclose()


class PaymentMessage(BaseModel):
    payment_id: int
    webhook_url: str
    attempt: int = 1


@broker.subscriber(queue=main_queue)
async def process_payment(msg: PaymentMessage):
    await asyncio.sleep(random.uniform(1, 3))
    simulated_status = (
        PaymentStatus.succeeded if random.random() > 0.1 else PaymentStatus.failed
    )

    async with AsyncSessionLocal() as db:
        payment = await process_payment_status(msg.payment_id, simulated_status, db)

    if not payment or payment.webhook_status == WebhookStatus.delivered:
        return

    webhook_success = False
    try:
        resp = await http_client.post(
            msg.webhook_url,
            json={"payment_id": msg.payment_id, "status": payment.status.value},
        )
        resp.raise_for_status()
        webhook_success = True
    except Exception as e:
        logger.warning("Webhook delivery failed for payment %s: %s", msg.payment_id, e)

    async with AsyncSessionLocal() as db:
        if webhook_success:
            await update_webhook_status(msg.payment_id, WebhookStatus.delivered, db)
        else:
            new_msg = msg.model_copy(update={"attempt": msg.attempt + 1})
            if msg.attempt == 1:
                await broker.publish(new_msg.model_dump(mode="json"), queue=retry_2s)
            elif msg.attempt == 2:
                await broker.publish(new_msg.model_dump(mode="json"), queue=retry_4s)
            else:
                await update_webhook_status(msg.payment_id, WebhookStatus.failed, db)
                await broker.publish(new_msg.model_dump(mode="json"), queue=dlq_queue)
