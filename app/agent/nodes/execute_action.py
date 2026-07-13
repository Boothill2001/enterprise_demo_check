"""
Node: execute_action — Thực hiện action SAU KHI được human approve.

WHY tách execute_action riêng khỏi execute_tools?
- execute_tools chạy READ-ONLY tools (get_student_profile, get_metrics, ...).
- execute_action chạy WRITE tools (send_email, create_task, update_status).
- Tách ra = rõ ràng đâu là đọc, đâu là ghi. Dễ audit, dễ rollback.

PHỎNG VẤN: "CQRS pattern là gì?"
→ Command Query Responsibility Segregation.
  Query (đọc) và Command (ghi) tách riêng.
  execute_tools = Query side, execute_action = Command side.
  Lợi ích: scale đọc/ghi độc lập, audit trail rõ ràng.
"""

import time
from typing import Any

from app.agent.state import AgentState


def execute_action_node(state: AgentState) -> dict[str, Any]:
    """
    Thực hiện action đã được approve.

    Logic:
    1. Check approval_status — chỉ execute nếu "approved"
    2. Lấy action tool từ pending_action
    3. Gọi tool (stub/registry)
    4. Ghi kết quả vào tool_results
    5. Emit StepEvent

    Nếu rejected → ghi note, KHÔNG execute.
    """
    start = time.time()

    approval_status = state.get("approval_status", "none")
    pending_action = state.get("pending_action", {})
    tool_name = (pending_action or {}).get("proposed_tool", "unknown")
    student_id = state.get("student_id", "")
    org_id = state.get("org_id", "org_001")

    tool_results = list(state.get("tool_results", []))
    errors = list(state.get("errors", []))

    if approval_status == "approved":
        # --- Gọi action tool ---
        # Dùng stub vì registry tools có signature khác với args hiện tại.
        # TODO: Khi registry tools cập nhật signature → đổi lại dùng registry.
        from app.agent.nodes.execute_tools import _stub_call_tool as call_tool

        try:
            result = call_tool(
                tool_name,
                student_id=student_id,
                org_id=org_id,
                query=state.get("query", ""),
            )
            success = True
            error_msg = None
        except Exception as e:
            result = {"error": str(e), "tool": tool_name}
            success = False
            error_msg = str(e)
            errors.append({
                "step": f"execute_action.{tool_name}",
                "message": error_msg,
                "timestamp": time.time(),
            })

        tool_results.append({
            "tool": tool_name,
            "result": result,
            "latency_ms": round((time.time() - start) * 1000, 2),
            "success": success,
            "is_action": True,
        })

        status = "completed" if success else "failed"
        explanation = (
            f"Action '{tool_name}' đã được APPROVED và thực thi thành công."
            if success
            else f"Action '{tool_name}' đã được approved nhưng thực thi THẤT BẠI: {error_msg}"
        )
    elif approval_status == "rejected":
        status = "skipped"
        explanation = (
            f"Action '{tool_name}' bị REJECTED bởi human reviewer. "
            "Không thực hiện action. Agent sẽ thông báo cho user."
        )
        result = {"status": "rejected", "action": tool_name}
        success = False
    else:
        # Không nên đến đây, nhưng defensive coding
        status = "skipped"
        explanation = f"Approval status không hợp lệ: '{approval_status}'. Skip action."
        result = {"status": "skipped", "reason": f"Invalid approval status: {approval_status}"}
        success = False

    latency_ms = round((time.time() - start) * 1000, 2)

    event = {
        "step_id": "execute_action",
        "step_name": f"Execute Action: {tool_name}",
        "status": status,
        "input": {
            "tool": tool_name,
            "approval_status": approval_status,
        },
        "output": {
            "success": success,
            "result_preview": str(result)[:200],
        },
        "latency_ms": latency_ms,
        "retry_count": 0,
        "error": error_msg if approval_status == "approved" and not success else None,
        "explanation": explanation,
    }

    timestamps = dict(state.get("timestamps", {}))
    timestamps["execute_action_end"] = time.time()

    existing_events = list(state.get("events", []))
    existing_events.append(event)

    return {
        "tool_results": tool_results,
        "errors": errors,
        "events": existing_events,
        "timestamps": timestamps,
    }
