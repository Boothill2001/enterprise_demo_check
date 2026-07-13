"""
Structured JSON logging — log có cấu trúc thay vì print() lung tung.

WHY structured logging thay vì print()?
- print("error!") → không biết error ở đâu, lúc nào, ai gây ra, run nào.
- structured log:
    {"level": "error", "node": "execute_tools", "run_id": "run_123",
     "error": "timeout", "timestamp": "2024-04-13T10:00:00Z"}
  → Có thể filter, search, alert dựa trên bất kỳ field nào.

PHỎNG VẤN: "Production logging cần gì?"
→ 1. Structured format (JSON) — máy đọc được, có thể query.
   2. Correlation ID (run_id/trace_id) — liên kết tất cả logs của 1 request.
   3. Log levels (DEBUG/INFO/WARN/ERROR) — filter theo mức độ nghiêm trọng.
   4. Rotation — file log quá lớn → tự động split/xóa cũ.
   5. Centralized storage — tập trung logs từ nhiều server (ELK, Datadog, CloudWatch).

PHỎNG VẤN: "Correlation ID dùng để làm gì?"
→ 1 request đi qua 5 services → mỗi service log ra 10 dòng → 50 dòng log.
  Correlation ID (run_id) giúp tìm TẤT CẢ 50 dòng liên quan đến 1 request.
  Không có correlation ID → phải tìm kim trong đống rơm.
"""

import json
import logging
import sys
from datetime import datetime, timezone
from typing import Any, Optional


# ---------------------------------------------------------------------------
# JSON Formatter — biến log message thành JSON
# ---------------------------------------------------------------------------

class StructuredJsonFormatter(logging.Formatter):
    """
    Custom formatter: output JSON thay vì plain text.

    WHY JSON format?
    → Log aggregation tools (ELK, Splunk, Datadog) parse JSON tự động.
      Plain text cần regex parsing → dễ sai, khó maintain.
    """

    def format(self, record: logging.LogRecord) -> str:
        log_entry = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        # Thêm extra fields nếu có (run_id, trace_id, v.v.)
        if hasattr(record, "extra_data"):
            log_entry.update(record.extra_data)
        if record.exc_info and record.exc_info[1]:
            log_entry["exception"] = str(record.exc_info[1])
        return json.dumps(log_entry, ensure_ascii=False, default=str)


# ---------------------------------------------------------------------------
# Logger factory
# ---------------------------------------------------------------------------

def get_structured_logger(name: str) -> logging.Logger:
    """
    Tạo logger với JSON formatter.

    Parameters:
        name: tên logger (thường là module name, ví dụ "agent.nodes.classify")

    WHY factory function?
    → Đảm bảo MỌI logger trong hệ thống dùng cùng format.
      Nếu mỗi module tự config logger → format khác nhau → khó parse.
    """
    logger = logging.getLogger(name)

    # Tránh add handler nhiều lần nếu logger đã được config
    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(StructuredJsonFormatter())
        logger.addHandler(handler)
        logger.setLevel(logging.DEBUG)

    return logger


# ---------------------------------------------------------------------------
# Module-level logger instance
# ---------------------------------------------------------------------------
_logger = get_structured_logger("app.monitoring")


# ---------------------------------------------------------------------------
# Convenience functions — gọi từ bất kỳ đâu trong hệ thống
# ---------------------------------------------------------------------------

def log_step(
    run_id: str,
    trace_id: str,
    step_id: str,
    status: str,
    latency_ms: float,
    error: Optional[str] = None,
    extra: Optional[dict[str, Any]] = None,
) -> None:
    """
    Log 1 step execution trong agent pipeline.

    Ví dụ: log_step("run_123", "trace_abc", "classify_intent", "completed", 45.2)
    Output JSON: {"run_id": "run_123", "step_id": "classify_intent", "status": "completed", ...}
    """
    data = {
        "event": "step_execution",
        "run_id": run_id,
        "trace_id": trace_id,
        "step_id": step_id,
        "status": status,
        "latency_ms": round(latency_ms, 2),
    }
    if error:
        data["error"] = error
    if extra:
        data.update(extra)

    record = _logger.makeRecord(
        name=_logger.name,
        level=logging.ERROR if error else logging.INFO,
        fn="",
        lno=0,
        msg=f"Step {step_id}: {status}",
        args=(),
        exc_info=None,
    )
    record.extra_data = data  # type: ignore[attr-defined]
    _logger.handle(record)


def log_tool_call(
    run_id: str,
    tool_name: str,
    args: dict,
    result: Any,
    latency_ms: float,
    error: Optional[str] = None,
) -> None:
    """
    Log 1 tool call (function calling).

    WHY log tool calls riêng?
    → Tool calls là điểm tương tác với external services.
      Khi debug, cần biết: tool nào gọi, args gì, kết quả gì, mất bao lâu.
      Đây là data quan trọng nhất khi tracing agent behavior.
    """
    data = {
        "event": "tool_call",
        "run_id": run_id,
        "tool_name": tool_name,
        "args": args,
        "result_preview": str(result)[:500],  # Truncate để tránh log quá dài
        "latency_ms": round(latency_ms, 2),
    }
    if error:
        data["error"] = error

    record = _logger.makeRecord(
        name=_logger.name,
        level=logging.ERROR if error else logging.INFO,
        fn="",
        lno=0,
        msg=f"Tool call: {tool_name}",
        args=(),
        exc_info=None,
    )
    record.extra_data = data  # type: ignore[attr-defined]
    _logger.handle(record)


def log_event(
    run_id: str,
    event_type: str,
    message: str,
    level: str = "INFO",
    extra: Optional[dict[str, Any]] = None,
) -> None:
    """
    Log 1 event tổng quát (không phải step hay tool call).

    Dùng cho: approval events, webhook events, circuit breaker state changes, v.v.
    """
    data = {
        "event": event_type,
        "run_id": run_id,
    }
    if extra:
        data.update(extra)

    log_level = getattr(logging, level.upper(), logging.INFO)
    record = _logger.makeRecord(
        name=_logger.name,
        level=log_level,
        fn="",
        lno=0,
        msg=message,
        args=(),
        exc_info=None,
    )
    record.extra_data = data  # type: ignore[attr-defined]
    _logger.handle(record)
