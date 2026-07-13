"""
Node: check_permission — Kiểm tra quyền truy cập TRƯỚC KHI agent làm bất kỳ điều gì.

WHY đây là node ĐẦU TIÊN trong pipeline?
- Security principle: "Deny by default, allow explicitly."
- Nếu user không có quyền → dừng ngay, không tốn compute cho các bước sau.
- Mọi action đều phải qua cửa này, không có ngoại lệ.

PHỎNG VẤN: "Tại sao check permission ở application layer, không phải ở database?"
→ Database-level security (Row Level Security) chỉ bảo vệ data layer.
  Application-level permission check bảo vệ LOGIC layer — ví dụ:
  "support" role không được gửi email cho parent, dù có quyền đọc student data.
  → Cần CẢ HAI layers, defense in depth.
"""

import time
from typing import Any

from app.agent.state import AgentState


# === PERMISSION MATRIX ===
# PHỎNG VẤN: "Làm sao quản lý permissions mà không hardcode?"
# → Production: dùng RBAC service riêng (Casbin, OPA, custom).
#   Ở đây hardcode matrix để demo. Khi scale: chuyển sang config file hoặc DB.
ROLE_PERMISSIONS: dict[str, set[str]] = {
    "admin": {"investigation", "lead_scoring", "support_qa", "report_generation", "action"},
    "manager": {"investigation", "lead_scoring", "support_qa", "report_generation", "action"},
    "mentor": {"investigation", "support_qa", "report_generation"},
    "support": {"investigation", "support_qa", "lead_scoring", "report_generation", "action"},
}


def check_permission_node(state: AgentState) -> dict[str, Any]:
    """
    Kiểm tra user có quyền thực hiện query này không.

    Logic:
    1. Nếu simulate_failure == "permission_denied" → deny luôn (để demo)
    2. Check role trong ROLE_PERMISSIONS matrix
    3. Trả về permissions dict + StepEvent

    Returns:
        dict chứa permissions và events updates
    """
    start = time.time()

    user_role = state.get("user_role", "support")
    simulate = state.get("simulate_failure", "none")
    query = state.get("query", "")

    # --- Permission check ---
    # WHY không gọi app.permissions.checker ở đây?
    # → checker.check_permission() cần tool_name cụ thể, nhưng ở bước này
    #   chưa biết intent/tool nào sẽ dùng (classify_intent chạy SAU).
    #   → Dùng local ROLE_PERMISSIONS matrix để check role-level access.
    #   → Tool-level permission check sẽ được thực hiện trong execute_tools node.
    permission_result = None

    # --- Xử lý simulate_failure ---
    # WHY: Khi demo, cần show error handling hoạt động.
    # Interviewer thích thấy bạn CHỦNG handle edge cases.
    if simulate == "permission_denied":
        allowed = False
        reason = "Simulated permission denied (demo mode)"
    elif permission_result is not None:
        # PermissionResult là dataclass, truy cập bằng attribute (không phải dict)
        allowed = getattr(permission_result, "allowed", True)
        reason = getattr(permission_result, "reason", "External permission check")
    else:
        # Fallback logic: check role permissions
        # Tạm thời allow all vì chưa biết intent (classify_intent chạy SAU)
        # → Trong production, sẽ check lại sau khi biết intent
        allowed_intents = ROLE_PERMISSIONS.get(user_role, set())
        # Ở bước này chưa biết intent, nên check role có tồn tại trong system không
        allowed = user_role in ROLE_PERMISSIONS
        reason = (
            f"Role '{user_role}' recognized, detailed intent check will follow"
            if allowed
            else f"Role '{user_role}' not found in permission matrix"
        )

    latency_ms = round((time.time() - start) * 1000, 2)

    # --- Tạo StepEvent ---
    # PHỎNG VẤN: "Tại sao mỗi node phải emit event?"
    # → Observability. Khi có bug, xem timeline events = biết ngay node nào fail.
    #   Không có events = debugging mù, tốn hàng giờ.
    event = {
        "step_id": "check_permission",
        "step_name": "Permission Check",
        "status": "completed" if allowed else "failed",
        "input": {"user_role": user_role, "org_id": state.get("org_id", "")},
        "output": {"allowed": allowed, "reason": reason},
        "latency_ms": latency_ms,
        "retry_count": 0,
        "error": None if allowed else reason,
        "explanation": (
            "Quyền hợp lệ — tiếp tục pipeline"
            if allowed
            else f"CHẶN: {reason}. Agent dừng tại đây, không xử lý tiếp."
        ),
    }

    # Cập nhật timestamps cho performance monitoring
    timestamps = dict(state.get("timestamps", {}))
    timestamps["check_permission_end"] = time.time()

    existing_events = list(state.get("events", []))
    existing_events.append(event)

    return {
        "permissions": {"allowed": allowed, "reason": reason, "user_role": user_role},
        "events": existing_events,
        "timestamps": timestamps,
    }
