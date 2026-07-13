"""
Node: classify_risk — Đánh giá mức độ rủi ro của query.

WHY cần risk classification?
- Quyết định có cần human approval hay không.
- "Xem thông tin student" = low risk → auto-execute.
- "Gửi email cho phụ huynh" = high risk → cần manager approve.

PHỎNG VẤN: "Risk assessment nên static rules hay ML model?"
→ Static rules: transparent, auditable, dễ explain cho stakeholder.
  ML model: linh hoạt hơn, nhưng "black box" → khó explain tại sao
  1 action bị classified là high risk.
  Production: static rules TRƯỚC, ML model BỔ SUNG sau khi có data.
  → Principle: "Start simple, add complexity only when needed."
"""

import time
from typing import Any

from app.agent.state import AgentState


# === RISK RULES ===
# Mapping đơn giản: intent → risk level
# Production: sẽ phức tạp hơn (xét thêm org policy, user history, data sensitivity)
INTENT_RISK_MAP: dict[str, str] = {
    "action": "high",           # Hành động thay đổi data → rủi ro cao nhất
    "lead_scoring": "medium",   # Đánh giá lead ảnh hưởng quyết định kinh doanh
    "investigation": "low",     # Chỉ xem data, không thay đổi gì
    "support_qa": "low",        # Đánh giá chất lượng, read-only
    "report_generation": "low", # Tạo report, read-only
}

# Từ khóa tăng risk level — nếu query chứa từ này, bump risk lên 1 bậc
RISK_ESCALATION_KEYWORDS: list[str] = [
    "delete", "remove", "xóa",
    "send email", "gửi email",
    "all students", "tất cả học viên",
    "bulk", "hàng loạt",
]


def classify_risk_node(state: AgentState) -> dict[str, Any]:
    """
    Đánh giá risk level dựa trên intent + query content.

    Logic:
    1. Base risk = INTENT_RISK_MAP[intent]
    2. Check escalation keywords → bump risk nếu match
    3. Emit StepEvent

    PHỎNG VẤN: "Risk escalation là gì?"
    → Khi phát hiện tín hiệu nguy hiểm trong query (ví dụ "delete all"),
      tự động tăng risk level lên 1 bậc. Safety mechanism.
    """
    start = time.time()

    intent = state.get("intent", "investigation")
    query = state.get("query", "").lower()

    # Base risk from intent
    risk_level = INTENT_RISK_MAP.get(intent, "low")
    escalated = False

    # Check escalation keywords
    for keyword in RISK_ESCALATION_KEYWORDS:
        if keyword in query:
            # Bump risk: low → medium, medium → high, high stays high
            if risk_level == "low":
                risk_level = "medium"
                escalated = True
            elif risk_level == "medium":
                risk_level = "high"
                escalated = True
            break  # 1 escalation là đủ

    latency_ms = round((time.time() - start) * 1000, 2)

    event = {
        "step_id": "classify_risk",
        "step_name": "Risk Classification",
        "status": "completed",
        "input": {"intent": intent, "query_preview": query[:80]},
        "output": {
            "risk_level": risk_level,
            "escalated": escalated,
            "base_risk": INTENT_RISK_MAP.get(intent, "low"),
        },
        "latency_ms": latency_ms,
        "retry_count": 0,
        "error": None,
        "explanation": (
            f"Risk = '{risk_level}' (intent '{intent}'). "
            + ("Đã escalate do phát hiện từ khóa nhạy cảm trong query." if escalated else "Không escalate.")
            + (" → Sẽ cần human approval." if risk_level == "high" else " → Tự động thực hiện.")
        ),
    }

    timestamps = dict(state.get("timestamps", {}))
    timestamps["classify_risk_end"] = time.time()

    existing_events = list(state.get("events", []))
    existing_events.append(event)

    return {
        "risk_level": risk_level,
        "events": existing_events,
        "timestamps": timestamps,
    }
