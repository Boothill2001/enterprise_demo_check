"""
SSE (Server-Sent Events) event schemas.

WHY SSE thay vì WebSocket?
- SSE đơn giản hơn: chỉ cần HTTP, không cần protocol riêng.
- One-way (server → client) là đủ cho use case này.
- Browser hỗ trợ native qua EventSource API.
- Không cần thư viện phức tạp.

PHỎNG VẤN: "Khi nào dùng SSE vs WebSocket?"
→ SSE: server push one-way (notifications, live updates, streaming).
  WebSocket: two-way real-time (chat, gaming, collaborative editing).
"""

from typing import Any

from pydantic import BaseModel


class SSEEvent(BaseModel):
    """Event gửi qua SSE stream."""
    event_type: str
    run_id: str
    data: dict[str, Any]
