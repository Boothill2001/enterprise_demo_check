"""
Outgoing webhook sender — gửi notification đến hệ thống bên ngoài.

WHY webhook? Khi event xảy ra trong hệ thống A, hệ thống B cần biết NGAY.
Thay vì B phải liên tục hỏi A (polling), A chủ động GỬI thông báo cho B.
Giống chuông cửa: khách đến → chuông kêu → bạn biết ngay.

PHỎNG VẤN: "Webhook vs Polling vs WebSocket?"
→ Polling: B hỏi A mỗi 5 giây "có gì mới không?" → lãng phí bandwidth khi không có gì mới.
  Webhook: A gửi cho B khi có event → hiệu quả, real-time, nhưng B phải expose endpoint.
  WebSocket: kết nối 2 chiều liên tục → real-time nhất nhưng phức tạp hơn.
  Webhook phù hợp cho server-to-server notification.

PHỎNG VẤN: "Webhook có guarantee delivery không?"
→ Không. Webhook là fire-and-forget. Nếu receiver down → mất event.
  Production cần: retry queue, dead letter queue, delivery tracking.
  Demo này dùng in-memory log để track.
"""

import httpx
from datetime import datetime, timezone


# ---------------------------------------------------------------------------
# In-memory webhook log — để demo/debug, production dùng message queue
# ---------------------------------------------------------------------------
WEBHOOK_LOG: list[dict] = []


async def send_webhook(url: str, event_type: str, payload: dict) -> dict:
    """
    Gửi webhook notification đến URL bên ngoài.

    Parameters:
        url: endpoint nhận webhook (có thể rỗng = chỉ log, không gửi)
        event_type: loại event, ví dụ "approval.created", "action.completed"
        payload: data đính kèm event

    Returns:
        webhook_event dict đã tạo

    WHY fire-and-forget?
    → Webhook failure KHÔNG ĐƯỢC block main flow.
      Nếu gửi webhook fail mà block approval → user chờ vô ích.
      Ghi log failure, retry sau (trong production).
    """
    webhook_event = {
        "event_type": event_type,
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "payload": payload,
        "delivery_status": "pending",
    }

    # Luôn log vào memory (cho demo/debug)
    WEBHOOK_LOG.append(webhook_event)

    # Chỉ gửi HTTP request nếu có URL
    if url:
        try:
            async with httpx.AsyncClient() as client:
                response = await client.post(
                    url,
                    json=webhook_event,
                    timeout=5.0,
                    headers={"Content-Type": "application/json"},
                )
                webhook_event["delivery_status"] = "delivered"
                webhook_event["http_status"] = response.status_code
        except httpx.TimeoutException:
            # Timeout — server nhận quá chậm
            webhook_event["delivery_status"] = "timeout"
        except Exception as e:
            # Bất kỳ lỗi nào khác — log nhưng KHÔNG raise
            webhook_event["delivery_status"] = "failed"
            webhook_event["error"] = str(e)

    return webhook_event


def get_webhook_log() -> list[dict]:
    """Trả về toàn bộ webhook log. Dùng cho debug/monitoring."""
    return list(WEBHOOK_LOG)


def clear_webhook_log() -> int:
    """Xóa webhook log. Trả về số entries đã xóa. Dùng cho testing."""
    count = len(WEBHOOK_LOG)
    WEBHOOK_LOG.clear()
    return count
