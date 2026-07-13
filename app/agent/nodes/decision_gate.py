"""
Node: decision_gate — Quyết định có cần human approval hay không.

WHY cần decision gate?
- Không phải mọi action đều an toàn để auto-execute.
- "Xem thông tin student" → OK, tự chạy.
- "Gửi email cho 100 phụ huynh" → CẦN human review trước.

PHỎNG VẤN: "Human-in-the-loop (HITL) là gì? Tại sao quan trọng?"
→ AI không hoàn hảo. HITL = human kiểm tra quyết định của AI TRƯỚC KHI
  thực hiện hành động không thể undo (gửi email, xóa data, charge tiền).
  → Giảm risk, tăng trust, đáp ứng compliance requirements.

PHỎNG VẤN: "HITL có làm chậm hệ thống không?"
→ Chỉ khi risk_level == "high" hoặc intent == "action".
  ~90% queries là investigation/report → tự chạy, không chờ approval.
  → Trade-off: chậm hơn cho 10% high-risk queries, nhưng an toàn hơn cho ALL queries.
"""

import time
from typing import Any

from app.agent.state import AgentState


def decision_gate_node(state: AgentState) -> dict[str, Any]:
    """
    Quyết định route tiếp theo: cần approval hay tự chạy.

    Rules (đơn giản, deterministic, dễ audit):
    1. risk_level == "high" → cần approval
    2. intent == "action" → cần approval (action thay đổi data)
    3. Còn lại → tự chạy, skip approval

    Returns:
        dict với approval_status và pending_action (nếu cần approval)
    """
    start = time.time()

    risk_level = state.get("risk_level", "low")
    intent = state.get("intent", "investigation")
    query = state.get("query", "")
    evidence = state.get("evidence", [])

    # --- Decision logic ---
    needs_approval = risk_level == "high" or intent == "action"

    # Tạo pending_action nếu cần approval
    pending_action = None
    if needs_approval:
        # Tìm action tool trong plan (nếu có)
        plan = state.get("plan", [])
        action_tools = [
            s for s in plan
            if s.get("tool") in ("send_parent_message", "create_followup_task", "update_student_status")
        ]
        proposed_tool = action_tools[0] if action_tools else {"tool": "unknown_action", "description": "Unknown"}

        pending_action = {
            "proposed_tool": proposed_tool.get("tool", "unknown"),
            "description": proposed_tool.get("description", ""),
            "reason": (
                f"Risk level '{risk_level}' và/hoặc intent '{intent}' yêu cầu human approval. "
                "Hành động này thay đổi data hoặc gửi communication."
            ),
            "query": query,
        }

    latency_ms = round((time.time() - start) * 1000, 2)

    event = {
        "step_id": "decision_gate",
        "step_name": "Decision Gate (HITL Check)",
        "status": "completed",
        "input": {"risk_level": risk_level, "intent": intent},
        "output": {
            "needs_approval": needs_approval,
            "reason": (
                f"Risk='{risk_level}', Intent='{intent}' → {'CẦN' if needs_approval else 'KHÔNG CẦN'} approval"
            ),
        },
        "latency_ms": latency_ms,
        "retry_count": 0,
        "error": None,
        "explanation": (
            f"Decision gate: risk='{risk_level}', intent='{intent}'. "
            + (
                "→ YÊU CẦU human approval trước khi thực hiện. Chuyển sang wait_for_approval node."
                if needs_approval
                else "→ An toàn để tự chạy. Chuyển thẳng sang generate_response."
            )
        ),
    }

    timestamps = dict(state.get("timestamps", {}))
    timestamps["decision_gate_end"] = time.time()

    existing_events = list(state.get("events", []))
    existing_events.append(event)

    return {
        "pending_action": pending_action,
        "approval_status": "pending" if needs_approval else "none",
        "events": existing_events,
        "timestamps": timestamps,
    }
