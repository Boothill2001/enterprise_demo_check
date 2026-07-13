"""
SQLite operations for audit — đọc/ghi audit logs vào database.

WHY tách db.py ra khỏi logger.py?
→ db.py = data access layer (SQL thuần).
  logger.py = business logic layer (kết hợp structured log + DB writes).
  Khi đổi database (SQLite → PostgreSQL), chỉ sửa db.py.

PHỎNG VẤN: "Audit log khác application log như thế nào?"
→ Application log: debug/tracing, có thể xóa sau 30 ngày.
  Audit log: compliance/security record, KHÔNG ĐƯỢC XÓA, lưu vĩnh viễn.
  Audit log phải immutable (chỉ INSERT, không UPDATE/DELETE).
  Đây là yêu cầu bắt buộc trong nhiều industry (healthcare, finance, education).

PHỎNG VẤN: "Tại sao audit log dùng database thay vì file?"
→ Database cho phép QUERY (filter by user, date, status).
  File log chỉ đọc tuần tự, rất khó tìm kiếm khi có hàng triệu dòng.
"""

import json
from typing import Optional

from app.database import get_db


def write_audit_log(
    run_id: str,
    trace_id: str,
    user_id: str,
    user_role: str,
    org_id: str,
    query: str,
    intent: str = "",
    risk_level: str = "",
    status: str = "",
    final_answer: str = "",
    total_latency_ms: float = 0.0,
    estimated_cost_usd: float = 0.0,
    error: str = "",
    events: Optional[list[dict]] = None,
) -> None:
    """
    Ghi 1 audit log entry vào database.

    WHY ghi tất cả fields?
    → Audit log phải chứa ĐỦ thông tin để reconstruct lại sự kiện.
      "Ai đã làm gì, lúc nào, kết quả ra sao, có lỗi không?"
      Thiếu bất kỳ field nào = audit log không đầy đủ = không đạt compliance.
    """
    events_json = json.dumps(events or [], ensure_ascii=False, default=str)

    with get_db() as conn:
        conn.execute(
            """
            INSERT INTO audit_logs
                (run_id, trace_id, user_id, user_role, org_id, query,
                 intent, risk_level, status, final_answer,
                 total_latency_ms, estimated_cost_usd, error, events_json)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                run_id, trace_id, user_id, user_role, org_id, query,
                intent, risk_level, status, final_answer,
                total_latency_ms, estimated_cost_usd, error, events_json,
            ),
        )
        conn.commit()


def write_step_log(
    run_id: str,
    step_id: str,
    step_name: str,
    status: str,
    input_json: str = "{}",
    output_json: str = "{}",
    latency_ms: float = 0.0,
    retry_count: int = 0,
    error: str = "",
) -> None:
    """
    Ghi 1 step log entry. Mỗi bước trong agent pipeline = 1 step log.

    WHY ghi từng step?
    → Khi agent cho kết quả sai, cần biết BƯỚC NÀO sai.
      Ví dụ: classify_intent đúng nhưng execute_tools sai → fix tool, không fix classifier.
    """
    with get_db() as conn:
        conn.execute(
            """
            INSERT INTO step_logs
                (run_id, step_id, step_name, status,
                 input_json, output_json, latency_ms, retry_count, error)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                run_id, step_id, step_name, status,
                input_json, output_json, latency_ms, retry_count, error,
            ),
        )
        conn.commit()


def get_recent_runs(limit: int = 50) -> list[dict]:
    """
    Lấy danh sách runs gần nhất.

    WHY ORDER BY created_at DESC?
    → Người dùng muốn xem runs MỚI NHẤT trước.
      Không ai muốn scroll qua 10000 runs cũ để tìm run vừa chạy.
    """
    with get_db() as conn:
        cursor = conn.execute(
            """
            SELECT run_id, trace_id, user_id, user_role, org_id, query,
                   intent, risk_level, status, total_latency_ms,
                   estimated_cost_usd, error, created_at
            FROM audit_logs
            ORDER BY created_at DESC
            LIMIT ?
            """,
            (limit,),
        )
        rows = cursor.fetchall()

    return [
        {
            "run_id": row["run_id"],
            "trace_id": row["trace_id"],
            "user_id": row["user_id"],
            "user_role": row["user_role"],
            "org_id": row["org_id"],
            "query": row["query"],
            "intent": row["intent"],
            "risk_level": row["risk_level"],
            "status": row["status"],
            "total_latency_ms": row["total_latency_ms"],
            "estimated_cost_usd": row["estimated_cost_usd"],
            "error": row["error"],
            "created_at": row["created_at"],
        }
        for row in rows
    ]


def get_run_detail(run_id: str) -> Optional[dict]:
    """
    Lấy chi tiết 1 run, bao gồm tất cả steps.

    WHY join audit_logs + step_logs?
    → 1 run có nhiều steps. Frontend cần hiển thị timeline:
      run overview (audit_logs) + chi tiết từng bước (step_logs).
    """
    with get_db() as conn:
        # Lấy audit log
        cursor = conn.execute(
            """
            SELECT run_id, trace_id, user_id, user_role, org_id, query,
                   intent, risk_level, status, final_answer,
                   total_latency_ms, estimated_cost_usd, error,
                   events_json, created_at
            FROM audit_logs
            WHERE run_id = ?
            """,
            (run_id,),
        )
        row = cursor.fetchone()

    if row is None:
        return None

    # Lấy step logs cho run này
    with get_db() as conn:
        step_cursor = conn.execute(
            """
            SELECT step_id, step_name, status, input_json, output_json,
                   latency_ms, retry_count, error, created_at
            FROM step_logs
            WHERE run_id = ?
            ORDER BY created_at ASC
            """,
            (run_id,),
        )
        step_rows = step_cursor.fetchall()

    steps = [
        {
            "step_id": s["step_id"],
            "step_name": s["step_name"],
            "status": s["status"],
            "input": json.loads(s["input_json"]) if s["input_json"] else {},
            "output": json.loads(s["output_json"]) if s["output_json"] else {},
            "latency_ms": s["latency_ms"],
            "retry_count": s["retry_count"],
            "error": s["error"],
            "created_at": s["created_at"],
        }
        for s in step_rows
    ]

    # Parse events_json
    events = []
    try:
        events = json.loads(row["events_json"]) if row["events_json"] else []
    except (json.JSONDecodeError, TypeError):
        events = []

    return {
        "run_id": row["run_id"],
        "trace_id": row["trace_id"],
        "user_id": row["user_id"],
        "user_role": row["user_role"],
        "org_id": row["org_id"],
        "query": row["query"],
        "intent": row["intent"],
        "risk_level": row["risk_level"],
        "status": row["status"],
        "final_answer": row["final_answer"],
        "total_latency_ms": row["total_latency_ms"],
        "estimated_cost_usd": row["estimated_cost_usd"],
        "error": row["error"],
        "events": events,
        "steps": steps,
        "created_at": row["created_at"],
    }
