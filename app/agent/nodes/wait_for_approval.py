"""
Node: wait_for_approval — Tạo approval request và chờ human review.

WHY node này tồn tại?
- Khi decision_gate xác định cần approval → node này tạo record trong
  HITL store → human reviewer thấy trên dashboard → approve/reject.
- Trong production: node này sẽ PAUSE graph execution và chờ webhook
  từ approval UI.

PHỎNG VẤN: "Làm sao pause LangGraph và resume khi approved?"
→ LangGraph hỗ trợ "interrupt" — graph dừng tại node, persist state
  vào checkpointer (Redis/PostgreSQL). Khi approved, resume từ đúng
  node đó với state đã persist.
  Demo mode: auto-approve để flow chạy suôn sẻ.

PHỎNG VẤN: "Nếu human không approve sau 24h thì sao?"
→ Timeout policy: auto-reject sau 24h + notify requester.
  Tránh requests treo vĩnh viễn (stale approvals).
"""

import time
import uuid
from typing import Any

from app.agent.state import AgentState


# In-memory store cho approvals — production: dùng database
_approval_store: dict[str, dict[str, Any]] = {}


def wait_for_approval_node(state: AgentState) -> dict[str, Any]:
    """
    Tạo approval request trong HITL store.

    Logic:
    1. Tạo approval_id unique
    2. Build approval record với context (query, evidence, proposed action)
    3. Lưu vào store
    4. Mock mode: AUTO-APPROVE ngay (để demo chạy được)
    5. Emit StepEvent

    Returns:
        dict với approval_status updated
    """
    start = time.time()

    pending_action = state.get("pending_action", {})
    run_id = state.get("run_id", "unknown")
    query = state.get("query", "")
    user_id = state.get("user_id", "unknown")
    user_role = state.get("user_role", "unknown")
    risk_level = state.get("risk_level", "low")
    evidence = state.get("evidence", [])

    # --- Tạo approval record ---
    approval_id = f"appr_{uuid.uuid4().hex[:8]}"

    approval_record = {
        "approval_id": approval_id,
        "run_id": run_id,
        "query": query,
        "user_id": user_id,
        "user_role": user_role,
        "proposed_action": pending_action or {},
        "risk_level": risk_level,
        "reason": (pending_action or {}).get("reason", "High risk action requires approval"),
        "evidence_summary": [
            {"source": e.get("source", ""), "reliability": e.get("reliability", "")}
            for e in evidence[:5]  # Chỉ lấy 5 evidence đầu để không quá dài
        ],
        "status": "pending",
        "created_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
    }

    # Lưu vào store
    _approval_store[approval_id] = approval_record

    # --- Thử lưu vào HITL module (nếu có) ---
    try:
        from app.hitl.approval import create_approval
        create_approval(approval_record)
    except (ImportError, AttributeError):
        pass  # HITL module chưa build, dùng local store

    # --- MOCK MODE: Auto-approve ---
    # WHY: Khi demo, không ai ngồi click "Approve" trên UI.
    # Auto-approve cho flow chạy xuyên suốt, interviewer thấy full pipeline.
    # Production: KHÔNG auto-approve. Dùng LangGraph interrupt + webhook.
    approval_status = "approved"  # Mock: auto-approve
    approval_record["status"] = "approved"
    approval_record["approved_by"] = "auto_approve_mock"
    approval_record["approved_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")

    latency_ms = round((time.time() - start) * 1000, 2)

    event = {
        "step_id": "wait_for_approval",
        "step_name": "Human Approval (HITL)",
        "status": "completed",
        "input": {
            "proposed_action": (pending_action or {}).get("proposed_tool", "unknown"),
            "risk_level": risk_level,
        },
        "output": {
            "approval_id": approval_id,
            "approval_status": approval_status,
            "approved_by": "auto_approve_mock",
        },
        "latency_ms": latency_ms,
        "retry_count": 0,
        "error": None,
        "explanation": (
            f"Tạo approval request '{approval_id}' cho action "
            f"'{(pending_action or {}).get('proposed_tool', 'unknown')}'. "
            f"Mock mode: TỰ ĐỘNG APPROVE. "
            "Production: sẽ pause tại đây và chờ human review trên dashboard."
        ),
    }

    timestamps = dict(state.get("timestamps", {}))
    timestamps["wait_for_approval_end"] = time.time()

    existing_events = list(state.get("events", []))
    existing_events.append(event)

    return {
        "approval_status": approval_status,
        "pending_action": {**(pending_action or {}), "approval_id": approval_id},
        "events": existing_events,
        "timestamps": timestamps,
    }


# === Helper functions cho approval management ===
# Dùng bởi API routes (GET /approvals, POST /approve, POST /reject)

def get_pending_approvals() -> list[dict[str, Any]]:
    """Lấy danh sách approvals đang pending."""
    return [a for a in _approval_store.values() if a.get("status") == "pending"]


def approve_approval(approval_id: str) -> dict[str, Any] | None:
    """Approve 1 approval request."""
    if approval_id in _approval_store:
        _approval_store[approval_id]["status"] = "approved"
        _approval_store[approval_id]["approved_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
        return _approval_store[approval_id]
    return None


def reject_approval(approval_id: str, reason: str = "") -> dict[str, Any] | None:
    """Reject 1 approval request."""
    if approval_id in _approval_store:
        _approval_store[approval_id]["status"] = "rejected"
        _approval_store[approval_id]["rejection_reason"] = reason
        _approval_store[approval_id]["rejected_at"] = time.strftime("%Y-%m-%dT%H:%M:%S")
        return _approval_store[approval_id]
    return None
