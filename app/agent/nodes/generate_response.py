"""
Node: generate_response — Tạo câu trả lời cuối cùng từ evidence + action results.

WHY template-based thay vì LLM generation?
- Mock mode: không cần API key, deterministic, dễ test.
- Production: sẽ dùng LLM để generate response tự nhiên hơn.
- Template cho demo vẫn rất tốt vì structured + đầy đủ thông tin.

PHỎNG VẤN: "Template vs LLM response generation?"
→ Template: fast, cheap, deterministic, nhưng rigid.
  LLM: natural, flexible, nhưng slow, expensive, non-deterministic.
  Enterprise approach: template cho standard reports, LLM cho ad-hoc queries.
  → Hybrid = best of both worlds.
"""

import time
from typing import Any

from app.agent.state import AgentState


# === RESPONSE TEMPLATES ===
# Mỗi intent có template riêng, điền data từ evidence.
RESPONSE_TEMPLATES: dict[str, str] = {
    "investigation": (
        "=== KẾT QUẢ ĐIỀU TRA ===\n\n"
        "Học viên: {student_name} ({student_id})\n"
        "Trạng thái: {student_status}\n"
        "Ngày không hoạt động: {days_inactive} ngày\n"
        "Churn risk: {churn_risk_level} ({churn_risk_score:.0%})\n\n"
        "--- Chi tiết ---\n"
        "- Hoàn thành: {completion_rate:.0%} ({completed}/{total} sessions)\n"
        "- Xu hướng: {trend}\n"
        "- Mentor: {mentor_name} (workload: {mentor_workload})\n\n"
        "--- Các yếu tố rủi ro ---\n{risk_factors}\n\n"
        "--- Đề xuất ---\n"
        "1. Liên hệ mentor {mentor_name} để follow-up\n"
        "2. Gửi tin nhắn động viên cho học viên\n"
        "3. Review lại learning path nếu completion rate < 70%"
    ),
    "lead_scoring": (
        "=== KẾT QUẢ CHẤM ĐIỂM LEAD ===\n\n"
        "Lead: {lead_name}\n"
        "Nguồn: {lead_source}\n"
        "Chương trình quan tâm: {program_interest}\n"
        "Ngân sách: {budget}\n\n"
        "--- Điểm số ---\n"
        "Score: {lead_score}/100 (Grade: {lead_grade})\n"
        "Đề xuất: {lead_recommendation}\n"
    ),
    "support_qa": (
        "=== KẾT QUẢ ĐÁNH GIÁ CHẤT LƯỢNG SUPPORT ===\n\n"
        "Ticket: {ticket_id}\n"
        "Vấn đề: {issue}\n"
        "Độ ưu tiên: {priority}\n\n"
        "--- Chất lượng cuộc gọi ---\n"
        "Score: {quality_score}/10\n"
        "Phản hồi: {quality_feedback}\n"
    ),
    "report_generation": (
        "=== BÁO CÁO OPERATIONS ===\n\n"
        "{report_summary}\n\n"
        "--- Highlights ---\n{report_highlights}\n"
    ),
    "action": (
        "=== KẾT QUẢ THỰC HIỆN HÀNH ĐỘNG ===\n\n"
        "Action: {action_tool}\n"
        "Trạng thái: {action_status}\n"
        "Chi tiết: {action_detail}\n"
    ),
}


def _extract_data_from_evidence(evidence: list[dict[str, Any]]) -> dict[str, Any]:
    """
    Trích xuất data từ evidence list thành flat dict cho template.

    WHY flat dict?
    → Template string dùng {key} format. Flat dict = dễ format.
      Nested dict cần custom logic → phức tạp không cần thiết cho demo.
    """
    data: dict[str, Any] = {}

    for item in evidence:
        source = item.get("source", "")
        result = item.get("data", {})

        if source == "get_student_profile":
            data["student_name"] = result.get("name", "N/A")
            data["student_id"] = result.get("student_id", "N/A")
            data["student_status"] = result.get("status", "N/A")
        elif source == "get_progress_history":
            data["days_inactive"] = result.get("days_since_last_active", 0)
            data["completion_rate"] = result.get("completion_rate", 0)
            data["completed"] = result.get("completed_sessions", 0)
            data["total"] = result.get("total_sessions", 0)
            data["trend"] = result.get("trend", "N/A")
        elif source == "get_churn_risk":
            data["churn_risk_level"] = result.get("risk_level", "N/A")
            data["churn_risk_score"] = result.get("risk_score", 0)
            factors = result.get("factors", [])
            data["risk_factors"] = "\n".join(f"  - {f}" for f in factors) if factors else "  Không có"
        elif source == "get_mentor_workload":
            data["mentor_name"] = result.get("mentor_name", "N/A")
            data["mentor_workload"] = result.get("workload_status", "N/A")
        elif source == "get_lead_inquiry_data":
            data["lead_name"] = result.get("name", "N/A")
            data["lead_source"] = result.get("source", "N/A")
            data["program_interest"] = result.get("program_interest", "N/A")
            data["budget"] = result.get("budget_range", "N/A")
        elif source == "score_lead":
            data["lead_score"] = result.get("score", 0)
            data["lead_grade"] = result.get("grade", "N/A")
            data["lead_recommendation"] = result.get("recommendation", "N/A")
        elif source == "get_support_ticket":
            data["ticket_id"] = result.get("ticket_id", "N/A")
            data["issue"] = result.get("issue", "N/A")
            data["priority"] = result.get("priority", "N/A")
        elif source == "score_support_quality":
            data["quality_score"] = result.get("quality_score", 0)
            data["quality_feedback"] = result.get("feedback", "N/A")
        elif source == "get_weekly_metrics":
            pass  # Data dùng trong generate_ops_report
        elif source == "generate_ops_report":
            data["report_summary"] = result.get("summary", "N/A")
            highlights = result.get("highlights", [])
            data["report_highlights"] = "\n".join(f"  - {h}" for h in highlights) if highlights else "  Không có"

    return data


def _build_action_response(state: AgentState, data: dict[str, Any]) -> str:
    """Build response cho action intent — cần check approval result."""
    approval_status = state.get("approval_status", "none")
    pending_action = state.get("pending_action", {})
    tool_name = (pending_action or {}).get("proposed_tool", "unknown")

    # Tìm action result trong tool_results
    tool_results = state.get("tool_results", [])
    action_result = None
    for tr in tool_results:
        if tr.get("is_action"):
            action_result = tr
            break

    if approval_status == "approved" and action_result and action_result.get("success"):
        data["action_tool"] = tool_name
        data["action_status"] = "Thành công (đã approve)"
        data["action_detail"] = str(action_result.get("result", {}))
    elif approval_status == "rejected":
        data["action_tool"] = tool_name
        data["action_status"] = "Bị từ chối bởi reviewer"
        data["action_detail"] = "Action không được thực hiện theo yêu cầu của reviewer."
    else:
        data["action_tool"] = tool_name
        data["action_status"] = "Không xác định"
        data["action_detail"] = f"Approval status: {approval_status}"

    try:
        return RESPONSE_TEMPLATES["action"].format(**data)
    except KeyError:
        return f"Action '{tool_name}': {approval_status}"


def generate_response_node(state: AgentState) -> dict[str, Any]:
    """
    Tạo final answer từ evidence + action results.

    Logic:
    1. Check nếu permission denied → trả error response
    2. Extract data từ evidence
    3. Format template theo intent
    4. Ghi audit log (stub)
    5. Emit final StepEvent
    """
    start = time.time()

    intent = state.get("intent", "investigation")
    evidence = state.get("evidence", [])
    permissions = state.get("permissions", {})
    errors = state.get("errors", [])

    # --- Check permission denied ---
    if not permissions.get("allowed", True):
        final_answer = (
            f"ACCESS DENIED: {permissions.get('reason', 'Không có quyền truy cập.')} "
            f"Vui lòng liên hệ admin để được cấp quyền."
        )
    elif errors and not evidence:
        # Toàn bộ tools failed → không có evidence
        error_msgs = "; ".join(e.get("message", "") for e in errors[:3])
        final_answer = (
            f"LỖI: Không thể xử lý yêu cầu. Các lỗi: {error_msgs}. "
            "Vui lòng thử lại hoặc liên hệ support."
        )
    else:
        # --- Extract data và format template ---
        data = _extract_data_from_evidence(evidence)

        if intent == "action":
            final_answer = _build_action_response(state, data)
        else:
            template = RESPONSE_TEMPLATES.get(intent, RESPONSE_TEMPLATES["investigation"])
            try:
                final_answer = template.format(**data)
            except KeyError as e:
                # Missing data key — tạo response với available data
                final_answer = (
                    f"Kết quả cho intent '{intent}' (một số data không khả dụng: {e}):\n\n"
                    + "\n".join(
                        f"- {item.get('source', 'unknown')}: {item.get('reliability', 'unknown')} reliability"
                        for item in evidence
                    )
                )

    # --- Audit log (stub) ---
    # Production: ghi vào database, kèm full trace cho compliance
    try:
        from app.audit.logger import log_run
        log_run({
            "run_id": state.get("run_id", ""),
            "trace_id": state.get("trace_id", ""),
            "query": state.get("query", ""),
            "intent": intent,
            "risk_level": state.get("risk_level", ""),
            "final_answer_preview": final_answer[:200],
            "timestamp": time.strftime("%Y-%m-%dT%H:%M:%S"),
        })
    except (ImportError, AttributeError):
        pass  # Audit module chưa build

    latency_ms = round((time.time() - start) * 1000, 2)

    event = {
        "step_id": "generate_response",
        "step_name": "Response Generation",
        "status": "completed",
        "input": {"intent": intent, "evidence_count": len(evidence)},
        "output": {"answer_length": len(final_answer)},
        "latency_ms": latency_ms,
        "retry_count": 0,
        "error": None,
        "explanation": (
            f"Tạo final response cho intent '{intent}' từ {len(evidence)} evidence items. "
            f"Response dài {len(final_answer)} ký tự. "
            "Đã ghi audit log (hoặc skip nếu audit module chưa có)."
        ),
    }

    timestamps = dict(state.get("timestamps", {}))
    timestamps["generate_response_end"] = time.time()
    timestamps["total_pipeline_ms"] = round(
        (time.time() - timestamps.get("start", time.time())) * 1000, 2
    )

    existing_events = list(state.get("events", []))
    existing_events.append(event)

    return {
        "final_answer": final_answer,
        "events": existing_events,
        "timestamps": timestamps,
    }
