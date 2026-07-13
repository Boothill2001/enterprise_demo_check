"""
High-level audit functions — kết hợp structured logging + database writes.

WHY kết hợp cả hai?
→ Structured log: real-time streaming (xem ngay trên terminal/Datadog).
  Audit DB: persistent storage (query lại sau 6 tháng).
  Cần CẢ HAI:
  - Khi debug → xem structured log (real-time, có context).
  - Khi audit/compliance → query database (filter, aggregate).

PHỎNG VẤN: "Logging architecture của bạn?"
→ Application code → gọi log_and_audit_run()
  → song song ghi vào:
     1. Structured log (JSON) → stdout → log aggregator (ELK/Datadog)
     2. Audit database (SQLite/PostgreSQL) → persistent storage
  Dual-write đảm bảo data có ở cả 2 nơi.
"""

import json
from typing import Optional

from app.monitoring.logger import get_structured_logger, log_step

_logger = get_structured_logger("app.audit")


def log_and_audit_run(response: dict, request: dict) -> None:
    """
    Ghi vào cả structured log VÀ audit database.

    Parameters:
        response: dict với các field từ AgentResponse
        request: dict với các field từ AgentRequest

    WHY nhận dict thay vì Pydantic model?
    → Flexible hơn. Caller có thể truyền dict hoặc model.dict().
      Tránh import circular dependency với schemas module.
    """
    from app.audit.db import write_audit_log

    # Chuẩn bị events data
    events = response.get("events", [])
    if events and hasattr(events[0], "dict"):
        # Pydantic models → convert to dict
        events = [e.dict() if hasattr(e, "dict") else e for e in events]

    # 1. Ghi vào audit database
    try:
        write_audit_log(
            run_id=response.get("run_id", ""),
            trace_id=response.get("trace_id", ""),
            user_id=request.get("user_id", ""),
            user_role=request.get("user_role", ""),
            org_id=request.get("org_id", ""),
            query=request.get("query", ""),
            intent=response.get("intent", ""),
            risk_level=response.get("risk_level", ""),
            status=response.get("status", ""),
            final_answer=response.get("final_answer", ""),
            total_latency_ms=response.get("total_latency_ms", 0.0),
            estimated_cost_usd=response.get("estimated_cost_usd", 0.0),
            error=response.get("error", ""),
            events=events,
        )
    except Exception as e:
        # Audit DB write fail KHÔNG được crash application
        # Nhưng PHẢI log error (mất audit data = nghiêm trọng)
        _logger.error(f"Failed to write audit log: {e}")

    # 2. Ghi structured log
    _logger.info(
        f"Run completed: {response.get('run_id', 'unknown')}",
        extra={
            "extra_data": {
                "event": "run_completed",
                "run_id": response.get("run_id", ""),
                "status": response.get("status", ""),
                "intent": response.get("intent", ""),
                "latency_ms": response.get("total_latency_ms", 0.0),
                "user_id": request.get("user_id", ""),
            }
        },
    )


def get_recent_runs(limit: int = 50) -> list[dict]:
    """
    Lấy danh sách runs gần nhất từ audit database.

    Delegate trực tiếp đến db module.
    WHY wrapper? Để caller không cần biết data đến từ đâu (DB/cache/API).
    """
    from app.audit.db import get_recent_runs as db_get
    return db_get(limit)


def get_run_detail(run_id: str) -> Optional[dict]:
    """
    Lấy chi tiết 1 run từ audit database.

    Bao gồm: audit log + tất cả step logs + events.
    """
    from app.audit.db import get_run_detail as db_get
    return db_get(run_id)
