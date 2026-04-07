from unittest.mock import patch

import pytest
from faststream.rabbit import TestRabbitBroker

from app.db.models import PaymentStatus, WebhookStatus
from app.workers.consumer import broker, main_queue, process_payment, retry_2s


@pytest.mark.asyncio
async def test_consumer_webhook_failure_triggers_retry():

    msg_payload = {
        "payment_id": 999,
        "webhook_url": "https://bad-url.com",
        "attempt": 1,
    }

    with (
        patch("app.workers.consumer.process_payment_status") as mock_process_db,
        patch("app.workers.consumer.update_webhook_status") as mock_update_db,
        patch("app.workers.consumer.http_client.post") as mock_http,
    ):

        class MockPayment:
            status = PaymentStatus.succeeded
            webhook_status = WebhookStatus.pending

        mock_process_db.return_value = MockPayment()
        mock_http.side_effect = Exception("Network Error")

        async with TestRabbitBroker(broker) as br:
            await br.publish(msg_payload, queue=main_queue.name)

            process_payment.mock.assert_called_once_with(msg_payload)

            br.publish.mock.assert_called_with(
                {"payment_id": 999, "webhook_url": "https://bad-url.com", "attempt": 2},
                queue=retry_2s,
            )

            mock_update_db.assert_not_called()
