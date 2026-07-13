"""
Node: execute_tools — Thực thi từng tool trong plan và thu thập kết quả.

WHY đây là node quan trọng nhất?
- Nơi agent THỰC SỰ LÀM VIỆC — gọi APIs, query databases, chạy computations.
- Nơi NHIỀU LỖI NHẤT xảy ra: timeout, invalid response, service down.
- Cần error handling CHẮC CHẮN: retry, circuit breaker, graceful degradation.

PHỎNG VẤN: "Nếu 1 tool fail, agent nên làm gì?"
→ KHÔNG dừng toàn bộ pipeline. Ghi lỗi, skip tool đó, tiếp tục tools còn lại.
  Final response sẽ ghi rõ "tool X failed, data incomplete" → user biết.
  → Principle: "Partial results > No results"

PHỎNG VẤN: "Tool execution nên sequential hay parallel?"
→ Tùy dependency. Nếu tools độc lập → parallel (nhanh hơn).
  Nếu tool B cần output của tool A → sequential.
  Ở đây: sequential cho đơn giản. Production: dùng asyncio.gather cho parallel.
"""

import asyncio
import time
from typing import Any

from app.agent.state import AgentState


# === STUB TOOL REGISTRY ===
# Module app.tools.registry sẽ được build ở phase sau.
# Hiện tại dùng stub trả mock data.
def _stub_call_tool(tool_name: str, **kwargs: Any) -> dict[str, Any]:
    """
    Stub implementation — trả mock data cho mỗi tool.

    WHY mock data chi tiết?
    → Khi demo, response phải TRÔNG THẬT. Interviewer đánh giá bạn qua
      chất lượng demo, không phải qua lời giải thích "cái này sẽ có data thật sau".
    """
    student_id = kwargs.get("student_id", "STU001")

    mock_results: dict[str, dict[str, Any]] = {
        "get_student_profile": {
            "student_id": student_id,
            "name": "Nguyễn Văn An",
            "email": "an.nguyen@example.com",
            "enrollment_date": "2025-09-01",
            "program": "Data Science Bootcamp",
            "status": "at_risk",
            "mentor_id": "mentor_003",
        },
        "get_progress_history": {
            "student_id": student_id,
            "total_sessions": 24,
            "completed_sessions": 18,
            "last_active": "2026-07-06",
            "days_since_last_active": 7,
            "completion_rate": 0.75,
            "trend": "declining",
        },
        "get_churn_risk": {
            "student_id": student_id,
            "risk_score": 0.78,
            "risk_level": "high",
            "factors": [
                "7 ngày không hoạt động",
                "Completion rate giảm 15% so với tháng trước",
                "Không tham gia 2 buổi mentor gần nhất",
            ],
        },
        "get_mentor_workload": {
            "mentor_id": "mentor_003",
            "mentor_name": "Trần Thị Bình",
            "current_students": 12,
            "max_capacity": 15,
            "avg_response_time_hours": 4.5,
            "workload_status": "moderate",
        },
        "get_lead_inquiry_data": {
            "lead_id": "LEAD_042",
            "name": "Phạm Minh Đức",
            "source": "Facebook Ads",
            "inquiry_date": "2026-07-10",
            "program_interest": "Full-stack Web Development",
            "budget_range": "15-20M VND",
        },
        "score_lead": {
            "lead_id": "LEAD_042",
            "score": 82,
            "grade": "A",
            "recommendation": "High-priority follow-up within 24h",
            "scoring_factors": {
                "budget_match": 0.9,
                "program_fit": 0.85,
                "engagement_level": 0.7,
            },
        },
        "get_support_ticket": {
            "ticket_id": "TKT_789",
            "student_id": student_id,
            "issue": "Không truy cập được khóa học online",
            "priority": "high",
            "created_at": "2026-07-12T10:30:00",
            "assigned_to": "support_agent_002",
        },
        "get_call_transcript": {
            "call_id": "CALL_456",
            "duration_minutes": 12,
            "summary": "Student phàn nàn không vào được platform 2 ngày. Agent hướng dẫn reset password thành công.",
            "sentiment": "neutral_to_positive",
        },
        "score_support_quality": {
            "call_id": "CALL_456",
            "quality_score": 7.5,
            "max_score": 10,
            "criteria": {
                "greeting": 8,
                "problem_identification": 7,
                "solution_provided": 8,
                "follow_up": 6,
                "empathy": 8,
            },
            "feedback": "Cần cải thiện follow-up — chưa hỏi student có cần hỗ trợ thêm không.",
        },
        "get_weekly_metrics": {
            "week": "2026-W28",
            "total_enrollments": 45,
            "active_students": 320,
            "churn_rate": 0.034,
            "support_tickets": 67,
            "avg_resolution_time_hours": 6.2,
            "nps_score": 42,
        },
        "generate_ops_report": {
            "report_id": "RPT_20260712",
            "summary": "Tuần 28: 45 enrollments mới, churn rate 3.4% (giảm 0.5% so với tuần trước). "
                       "NPS ổn định ở 42. Cần chú ý: 12 students có risk score > 0.7.",
            "highlights": [
                "Enrollment tăng 12% so với tuần trước",
                "Churn rate giảm nhẹ",
                "12 students cần intervention",
            ],
        },
        "send_parent_message": {
            "status": "sent",
            "message_id": "MSG_001",
            "recipient": "parent_of_STU001",
            "template": "student_progress_update",
        },
        "create_followup_task": {
            "task_id": "TASK_001",
            "assigned_to": "mentor_003",
            "due_date": "2026-07-15",
            "description": "Follow up với student An về tình trạng học tập",
        },
        "update_student_status": {
            "student_id": student_id,
            "old_status": "at_risk",
            "new_status": "under_review",
            "updated_by": "system",
        },
    }

    return mock_results.get(tool_name, {"status": "unknown_tool", "tool": tool_name})


def _get_call_tool():
    """
    Lấy hàm call_tool từ registry. Fallback sang stub nếu chưa có.

    WHY wrapper function?
    → Lazy import. Module registry có thể chưa tồn tại khi code này chạy.
      Import trong function = chỉ fail khi THỰC SỰ GỌI, không phải khi import module.

    NOTE: Hiện tại dùng stub vì registry tools có signature khác với args
    mà create_plan truyền vào. Khi registry tools được cập nhật để nhận
    đúng args format → đổi lại dùng registry.
    """
    # TODO: Khi registry tools đã cập nhật signature phù hợp,
    # uncomment block dưới và xóa return _stub_call_tool
    # try:
    #     from app.tools.registry import call_tool
    #     return call_tool
    # except (ImportError, AttributeError):
    #     return _stub_call_tool
    return _stub_call_tool


def _simulate_failure(failure_type: str, tool_name: str) -> dict[str, Any] | None:
    """
    Giả lập các loại lỗi để demo error handling.

    WHY: Interviewer muốn thấy bạn handle edge cases, không chỉ happy path.
    Simulate failure cho phép demo error handling mà không cần service thật bị down.
    """
    if failure_type == "tool_timeout":
        # Simulate timeout — sleep rồi raise
        time.sleep(0.5)  # Giả lập slow tool (production: 30s timeout)
        return {"error": "Tool timeout after 500ms", "tool": tool_name}
    elif failure_type == "malformed_args":
        return {"error": f"Invalid arguments for tool '{tool_name}'", "tool": tool_name}
    return None


def execute_tools_node(state: AgentState) -> dict[str, Any]:
    """
    Thực thi từng tool trong plan, thu thập kết quả.

    Logic:
    1. Lấy plan từ state
    2. Loop qua từng tool trong plan
    3. Nếu simulate_failure → inject lỗi ở tool đầu tiên
    4. Gọi tool, ghi latency, ghi result
    5. Emit StepEvent cho MỖI tool call (frontend thấy progress real-time)
    """
    start = time.time()

    plan = state.get("plan", [])
    simulate = state.get("simulate_failure", "none")
    call_tool = _get_call_tool()

    tool_results: list[dict[str, Any]] = []
    new_events: list[dict[str, Any]] = list(state.get("events", []))
    errors: list[dict[str, Any]] = list(state.get("errors", []))

    for i, step in enumerate(plan):
        tool_name = step.get("tool", "unknown")
        tool_args = step.get("args", {})
        tool_start = time.time()

        try:
            # --- Simulate failure ở tool đầu tiên (nếu có) ---
            if i == 0 and simulate not in ("none", "permission_denied"):
                failure_result = _simulate_failure(simulate, tool_name)
                if failure_result:
                    raise RuntimeError(failure_result.get("error", "Simulated failure"))

            # --- Gọi tool thật ---
            result = call_tool(tool_name, **tool_args)
            success = True
            error_msg = None

        except Exception as e:
            # PHỎNG VẤN: "Tại sao catch Exception thay vì specific exceptions?"
            # → Ở orchestration layer, BẤT KỲ lỗi nào cũng phải được handle.
            #   Nếu miss 1 exception type → toàn bộ pipeline crash.
            #   Specific exceptions vẫn log chi tiết trong error message.
            result = {"error": str(e), "tool": tool_name}
            success = False
            error_msg = str(e)
            errors.append({
                "step": f"execute_tools.{tool_name}",
                "message": error_msg,
                "timestamp": time.time(),
            })

        tool_latency = round((time.time() - tool_start) * 1000, 2)

        # Ghi kết quả
        tool_results.append({
            "tool": tool_name,
            "result": result,
            "latency_ms": tool_latency,
            "success": success,
            "step_index": i,
        })

        # Emit StepEvent cho MỖI tool call
        # WHY: Frontend render từng tool card khi nhận event → user thấy progress
        event = {
            "step_id": f"execute_tool_{tool_name}",
            "step_name": f"Tool: {step.get('description', tool_name)}",
            "status": "completed" if success else "failed",
            "input": {"tool": tool_name, "args_keys": list(tool_args.keys())},
            "output": {"success": success, "result_keys": list(result.keys()) if isinstance(result, dict) else []},
            "latency_ms": tool_latency,
            "retry_count": 0,
            "error": error_msg,
            "explanation": (
                f"Tool '{tool_name}' thực thi thành công trong {tool_latency}ms."
                if success
                else f"Tool '{tool_name}' THẤT BẠI: {error_msg}. Pipeline tiếp tục với các tools còn lại."
            ),
        }
        new_events.append(event)

    total_latency = round((time.time() - start) * 1000, 2)

    # Summary event cho toàn bộ execution phase
    success_count = sum(1 for r in tool_results if r["success"])
    summary_event = {
        "step_id": "execute_tools_summary",
        "step_name": "Tool Execution Summary",
        "status": "completed" if success_count == len(plan) else "partial",
        "input": {"total_tools": len(plan)},
        "output": {
            "success_count": success_count,
            "fail_count": len(plan) - success_count,
            "total_latency_ms": total_latency,
        },
        "latency_ms": total_latency,
        "retry_count": 0,
        "error": None if success_count == len(plan) else f"{len(plan) - success_count} tools failed",
        "explanation": (
            f"Hoàn thành {success_count}/{len(plan)} tools trong {total_latency}ms. "
            + ("Tất cả thành công." if success_count == len(plan) else "Một số tools thất bại — kết quả sẽ bị thiếu.")
        ),
    }
    new_events.append(summary_event)

    timestamps = dict(state.get("timestamps", {}))
    timestamps["execute_tools_end"] = time.time()

    return {
        "tool_results": tool_results,
        "current_step": len(plan),
        "events": new_events,
        "errors": errors,
        "timestamps": timestamps,
    }
