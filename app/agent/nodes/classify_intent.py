"""
Node: classify_intent — Phân loại query thuộc intent nào.

WHY cần phân loại intent?
- Mỗi intent cần tools KHÁC NHAU. Ví dụ:
  - "Kiểm tra học viên" → cần get_student_profile, get_progress_history
  - "Chấm điểm lead" → cần get_lead_inquiry_data, score_lead
- Không phân loại = gọi TẤT CẢ tools = lãng phí thời gian + tiền.

PHỎNG VẤN: "Keyword matching vs LLM classification?"
→ Keyword matching: nhanh, deterministic, dễ test, nhưng giòn (brittle).
  LLM classification: linh hoạt hơn, handle câu mơ hồ tốt hơn.
  Production: dùng LLM + fallback keyword matching.
  Demo: dùng keyword matching cho tốc độ và không cần API key.

PHỎNG VẤN: "Nếu query thuộc nhiều intent thì sao?"
→ Chọn intent có confidence cao nhất. Hoặc design multi-intent pipeline
  (phức tạp hơn, thường không cần cho MVP).
"""

import time
from typing import Any

from app.agent.state import AgentState


# === KEYWORD → INTENT MAPPING ===
# Thứ tự ưu tiên: check từ trên xuống, match đầu tiên thắng.
# WHY list of tuples thay vì dict?
# → Cần thứ tự ưu tiên. Dict không đảm bảo order trong Python < 3.7.
#   (Python 3.7+ dict giữ insertion order, nhưng list of tuples rõ ràng hơn)
INTENT_KEYWORDS: list[tuple[str, list[str]]] = [
    ("lead_scoring", ["score lead", "lead", "inquiry", "chấm điểm lead", "đánh giá lead"]),
    ("support_qa", ["qa", "quality", "ticket", "support quality", "chất lượng", "đánh giá cuộc gọi"]),
    ("report_generation", ["report", "weekly", "generate report", "báo cáo", "thống kê"]),
    ("action", ["send", "message", "update status", "create task", "gửi", "tạo task", "cập nhật"]),
    # investigation là default, không cần keywords
]


def classify_intent_node(state: AgentState) -> dict[str, Any]:
    """
    Phân loại query thành 1 trong 5 intents bằng keyword matching.

    Logic:
    1. Lowercase query
    2. Check từng keyword group theo thứ tự ưu tiên
    3. Match đầu tiên → intent đó
    4. Không match → default "investigation"

    PHỎNG VẤN: "Tại sao lowercase trước khi match?"
    → Case-insensitive matching. "LEAD" và "lead" phải cho cùng kết quả.
    """
    start = time.time()

    query = state.get("query", "").lower()
    intent = "investigation"  # default intent

    # Keyword matching — check từng group
    for candidate_intent, keywords in INTENT_KEYWORDS:
        for keyword in keywords:
            if keyword in query:
                intent = candidate_intent
                break
        if intent != "investigation":
            break

    # === Post-classification permission check ===
    # PHỎNG VẤN: "Tại sao check permission lần 2?"
    # → Lần 1 (check_permission node) check role có hợp lệ không.
    #   Lần 2 check role có quyền với INTENT CỤ THỂ không.
    #   Ví dụ: "support" role không được dùng "action" intent.
    from app.agent.nodes.check_permission import ROLE_PERMISSIONS
    user_role = state.get("user_role", "support")
    allowed_intents = ROLE_PERMISSIONS.get(user_role, set())

    intent_allowed = intent in allowed_intents
    if not intent_allowed:
        # Downgrade intent thay vì block hoàn toàn
        # → UX tốt hơn: user vẫn nhận được response, nhưng limited
        intent = "investigation"  # safe default mà mọi role đều có

    latency_ms = round((time.time() - start) * 1000, 2)

    event = {
        "step_id": "classify_intent",
        "step_name": "Intent Classification",
        "status": "completed",
        "input": {"query": state.get("query", ""), "user_role": user_role},
        "output": {
            "intent": intent,
            "method": "keyword_matching",
            "intent_allowed": intent_allowed,
        },
        "latency_ms": latency_ms,
        "retry_count": 0,
        "error": None,
        "explanation": (
            f"Query được phân loại là '{intent}' bằng keyword matching. "
            f"{'Intent phù hợp với quyền của role.' if intent_allowed else 'Intent gốc bị downgrade do không đủ quyền.'}"
        ),
    }

    timestamps = dict(state.get("timestamps", {}))
    timestamps["classify_intent_end"] = time.time()

    existing_events = list(state.get("events", []))
    existing_events.append(event)

    return {
        "intent": intent,
        "events": existing_events,
        "timestamps": timestamps,
    }
