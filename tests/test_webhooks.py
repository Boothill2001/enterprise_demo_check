"""Tests for webhook sender and handlers."""

import pytest

from app.webhooks.sender import WEBHOOK_LOG
from app.webhooks.handlers import handle_incoming_webhook, RECEIVED_WEBHOOKS


class TestWebhookHandlers:
    def setup_method(self):
        RECEIVED_WEBHOOKS.clear()

    @pytest.mark.asyncio
    async def test_handle_incoming_webhook(self):
        payload = {
            "event_type": "lead_status_changed",
            "lead_id": "LEAD001",
            "new_status": "qualified",
        }
        result = await handle_incoming_webhook(payload)
        assert result["status"] == "received"
        assert len(RECEIVED_WEBHOOKS) == 1

    @pytest.mark.asyncio
    async def test_handle_incoming_webhook_records_payload(self):
        payload = {"event_type": "test_event", "data": "hello"}
        await handle_incoming_webhook(payload)
        assert RECEIVED_WEBHOOKS[-1]["payload"] == payload
