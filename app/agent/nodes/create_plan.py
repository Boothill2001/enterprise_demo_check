"""
Node: create_plan — Lập kế hoạch tools cần gọi dựa trên intent.

WHY cần planning step riêng?
- Tách biệt "QUYết định làm gì" vs "THỰc hiện".
- Dễ audit: xem plan TRƯỚC khi execute → biết agent sẽ làm gì.
- Dễ test: test plan generation riêng, test execution riêng.

PHỎNG VẤN: "Plan-then-execute vs ReAct pattern?"
→ Plan-then-execute: deterministic, auditable, predictable cost.
  ReAct (reason-act loop): linh hoạt hơn, agent tự quyết tool tiếp theo.
  Chọn plan-then-execute cho enterprise vì:
  1. Auditable — compliance team cần biết agent sẽ làm gì TRƯỚC
  2. Predictable cost — biết trước số lượng API calls
  3. Deterministic — cùng input = cùng plan = dễ test
"""

import time
from typing import Any

from app.agent.state import AgentState


# === INTENT → TOOL PLAN MAPPING ===
# Mỗi intent có list tools cần gọi, theo thứ tự.
# PHỎNG VẤN: "Tại sao tools có thứ tự?"
# → Dependency chain. get_student_profile phải chạy TRƯỚC get_progress_history
#   vì progress_history cần student_id từ profile.
INTENT_TOOL_PLANS: dict[str, list[dict[str, Any]]] = {
    "investigation": [
        {"tool": "get_student_profile", "description": "Lấy thông tin học viên"},
        {"tool": "get_progress_history", "description": "Lấy lịch sử học tập"},
        {"tool": "get_churn_risk", "description": "Đánh giá nguy cơ bỏ học"},
        {"tool": "get_mentor_workload", "description": "Kiểm tra workload mentor"},
    ],
    "lead_scoring": [
        {"tool": "get_lead_inquiry_data", "description": "Lấy data inquiry từ CRM"},
        {"tool": "score_lead", "description": "Chấm điểm lead"},
    ],
    "support_qa": [
        {"tool": "get_support_ticket", "description": "Lấy support ticket"},
        {"tool": "get_call_transcript", "description": "Lấy transcript cuộc gọi"},
        {"tool": "score_support_quality", "description": "Đánh giá chất lượng support"},
    ],
    "report_generation": [
        {"tool": "get_weekly_metrics", "description": "Lấy metrics tuần"},
        {"tool": "generate_ops_report", "description": "Tạo báo cáo operations"},
    ],
    "action": [
        {"tool": "get_student_profile", "description": "Lấy thông tin học viên"},
        {"tool": "get_progress_history", "description": "Lấy lịch sử học tập"},
        # Action tool sẽ được thêm động dựa trên query content
    ],
}

# Từ khóa → action tool mapping
ACTION_TOOL_KEYWORDS: list[tuple[str, dict[str, str]]] = [
    ("send", {"tool": "send_parent_message", "description": "Gửi tin nhắn cho phụ huynh"}),
    ("message", {"tool": "send_parent_message", "description": "Gửi tin nhắn cho phụ huynh"}),
    ("gửi", {"tool": "send_parent_message", "description": "Gửi tin nhắn cho phụ huynh"}),
    ("create task", {"tool": "create_followup_task", "description": "Tạo follow-up task"}),
    ("tạo task", {"tool": "create_followup_task", "description": "Tạo follow-up task"}),
    ("update status", {"tool": "update_student_status", "description": "Cập nhật trạng thái học viên"}),
    ("cập nhật", {"tool": "update_student_status", "description": "Cập nhật trạng thái học viên"}),
]


def create_plan_node(state: AgentState) -> dict[str, Any]:
    """
    Tạo execution plan dựa trên intent.

    Logic:
    1. Lookup intent trong INTENT_TOOL_PLANS
    2. Nếu intent == "action": thêm action tool dựa trên query keywords
    3. Gắn args chung (student_id, org_id) vào mỗi tool call
    4. Emit StepEvent với plan chi tiết
    """
    start = time.time()

    intent = state.get("intent", "investigation")
    query = state.get("query", "").lower()
    student_id = state.get("student_id", "")
    org_id = state.get("org_id", "org_001")

    # Lấy base plan từ mapping
    base_plan = INTENT_TOOL_PLANS.get(intent, INTENT_TOOL_PLANS["investigation"])
    plan = [dict(item) for item in base_plan]  # deep copy để không mutate original

    # Nếu action intent → thêm action tool dựa trên query
    if intent == "action":
        action_tool = {"tool": "create_followup_task", "description": "Tạo follow-up task (default)"}
        for keyword, tool_info in ACTION_TOOL_KEYWORDS:
            if keyword in query:
                action_tool = dict(tool_info)
                break
        plan.append(action_tool)

    # Gắn args vào mỗi tool trong plan
    # WHY: Mỗi tool cần biết context (student_id, org_id) để query đúng data
    for step in plan:
        step["args"] = {
            "student_id": student_id,
            "org_id": org_id,
            "query": state.get("query", ""),
        }

    latency_ms = round((time.time() - start) * 1000, 2)

    # Tạo summary cho event — list tool names
    tool_names = [s["tool"] for s in plan]

    event = {
        "step_id": "create_plan",
        "step_name": "Execution Planning",
        "status": "completed",
        "input": {"intent": intent, "student_id": student_id},
        "output": {
            "plan_size": len(plan),
            "tools": tool_names,
        },
        "latency_ms": latency_ms,
        "retry_count": 0,
        "error": None,
        "explanation": (
            f"Lập kế hoạch cho intent '{intent}': sẽ gọi {len(plan)} tools "
            f"theo thứ tự [{', '.join(tool_names)}]. "
            "Mỗi tool có args context (student_id, org_id) để truy vấn đúng data."
        ),
    }

    timestamps = dict(state.get("timestamps", {}))
    timestamps["create_plan_end"] = time.time()

    existing_events = list(state.get("events", []))
    existing_events.append(event)

    return {
        "plan": plan,
        "current_step": 0,
        "events": existing_events,
        "timestamps": timestamps,
    }
