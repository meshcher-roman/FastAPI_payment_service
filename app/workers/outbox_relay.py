import asyncio
import logging
import signal

import asyncpg
from faststream.rabbit import RabbitBroker
from sqlalchemy.future import select

from app.core.config import settings
from app.db.database import AsyncSessionLocal
from app.db.models import OutboxEvent, OutboxStatus

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

stop_event = asyncio.Event()
new_event_signal = asyncio.Event()


def handle_sigterm(*args):
    stop_event.set()
    new_event_signal.set()


async def relay_outbox_events():
    broker = RabbitBroker(settings.RABBITMQ_URL)

    loop = asyncio.get_running_loop()
    loop.add_signal_handler(signal.SIGTERM, handle_sigterm)
    loop.add_signal_handler(signal.SIGINT, handle_sigterm)

    pg_conn = None

    while not stop_event.is_set():
        try:
            if pg_conn is None or pg_conn.is_closed():
                pg_conn = await asyncpg.connect(
                    settings.DATABASE_URL.replace("postgresql+asyncpg", "postgresql")
                )
                await pg_conn.add_listener(
                    "outbox_new", lambda *args: new_event_signal.set()
                )

            if not broker.connection:
                await broker.connect()

            async with AsyncSessionLocal() as session:
                stmt = (
                    select(OutboxEvent)
                    .where(OutboxEvent.status == OutboxStatus.pending)
                    .with_for_update(skip_locked=True)
                    .limit(50)
                )

                events = (await session.execute(stmt)).scalars().all()

                if events:
                    for event in events:
                        await broker.publish(event.payload, queue=event.event_type)
                        event.status = OutboxStatus.processed
                    await session.commit()
                else:
                    new_event_signal.clear()

            if not events:
                try:
                    await asyncio.wait_for(new_event_signal.wait(), timeout=10.0)
                except asyncio.TimeoutError:
                    pass

        except Exception as e:
            logger.error("Outbox Relay Error: %s. Retrying in 5s...", e)
            await asyncio.sleep(5.0)

    if pg_conn and not pg_conn.is_closed():
        await pg_conn.close()
    await broker.close()
