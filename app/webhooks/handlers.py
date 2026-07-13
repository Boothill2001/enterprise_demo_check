"""
Incoming webhook handler — nhận webhook từ hệ thống bên ngoài.

WHY cần incoming webhook?
→ Hệ thống không hoạt động đơn lẻ. Nó cần nhận sự kiện từ bên ngoài:
  - CRM thông báo lead status thay đổi → agent cập nhật context.
  - LMS thông báo student hoàn thành module → agent gửi congratulations.
  - Payment system thông báo refund hoàn tất → agent update case.

PHỎNG VẤN: "Incoming webhook cần validate gì?"
→ 1. Signature verification (HMAC) — chứng minh webhook đến từ sender hợp lệ.
   2. Timestamp check — reject webhook cũ hơn 5 phút (chống replay attack).
   3. Idempotency key — xử lý duplicate webhook.
   Demo này đơn giản hóa, chỉ nhận và log.
"""

from datetime import datetime, timezone
from typing import Any


# ---------------------------------------------------------------------------
# In-memory received webhook log
# ---------------------------------------------------------------------------
RECEIVED_WEBHOOKS: list[dict] = []


async def handle_incoming_webhook(payload: dict[str, Any]) -> dict:
    """
    Nhận và xử lý webhook từ hệ thống bên ngoài.

    Parameters:
        payload: data từ external system (CRM, LMS, Payment, v.v.)

    Returns:
        dict với status = "received" (acknowledge ngay cho sender)

    WHY acknowledge ngay?
    → Sender có timeout (thường 5-10s). Nếu ta xử lý lâu mà chưa trả về,
      sender sẽ retry → duplicate events. Best practice:
      1. Nhận webhook → validate → trả "received" NGAY.
      2. Xử lý async ở background (queue/worker).
    """
    record = {
        "received_at": datetime.now(timezone.utc).isoformat(),
        "payload": payload,
        "processed": False,
    }
    RECEIVED_WEBHOOKS.append(record)

    # Trong production, đây là nơi dispatch event đến worker/queue
    # Ví dụ: await message_queue.publish("webhook.received", payload)
    record["processed"] = True

    return {"status": "received", "message": "Webhook processed successfully"}


def get_received_webhooks() -> list[dict]:
    """Trả về tất cả webhook đã nhận. Dùng cho debug/audit."""
    return list(RECEIVED_WEBHOOKS)


def clear_received_webhooks() -> int:
    """Xóa log webhook đã nhận. Dùng cho testing."""
    count = len(RECEIVED_WEBHOOKS)
    RECEIVED_WEBHOOKS.clear()
    return count
