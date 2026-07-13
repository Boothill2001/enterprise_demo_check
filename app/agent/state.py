"""
AgentState — TypedDict chứa TOÀN BỘ dữ liệu chảy qua LangGraph pipeline.

WHY TypedDict thay vì Pydantic?
- LangGraph yêu cầu state phải là TypedDict (hoặc dataclass).
- Mỗi node nhận state, đọc fields cần thiết, rồi trả dict chứa
  CHỈ CÁC FIELDS CẦN CẬP NHẬT → LangGraph merge vào state gốc.
- TypedDict cho type hints mà KHÔNG có runtime overhead như Pydantic.

PHỎNG VẤN: "Tại sao state là flat dict thay vì nested objects?"
→ Flat state = dễ serialize (JSON), dễ debug, dễ log.
  Nested objects gây khó khăn khi merge partial updates trong LangGraph.

PHỎNG VẤN: "Nếu state quá lớn thì sao?"
→ Trong production, dùng checkpointer (Redis/PostgreSQL) để persist state.
  Mỗi node chỉ load fields cần thiết, không load toàn bộ state vào memory.
"""

from typing import Any, TypedDict


class AgentState(TypedDict, total=False):
    """
    Toàn bộ state cho 1 lần chạy agent.

    total=False nghĩa là KHÔNG field nào bắt buộc khi khởi tạo.
    Điều này cho phép mỗi node chỉ trả về fields nó cập nhật,
    thay vì phải trả về toàn bộ state.

    Chia thành các nhóm logic:
    1. Metadata: run_id, trace_id — tracing & debugging
    2. Input: query, user info — data từ request
    3. Classification: intent, risk — agent phân loại query
    4. Planning: plan, current_step — agent lập kế hoạch
    5. Execution: tool_results, evidence — kết quả chạy tools
    6. HITL: pending_action, approval_status — human-in-the-loop
    7. Output: final_answer, events — kết quả cuối cùng
    """

    # === 1. METADATA — theo dõi và debug từng request ===
    # run_id: unique ID cho mỗi lần chạy, dùng trong logs & audit
    run_id: str
    # trace_id: ID xuyên suốt từ frontend → backend → tools, dùng cho distributed tracing
    trace_id: str

    # === 2. INPUT — data từ user request ===
    query: str
    user_role: str       # support / mentor / manager / admin
    user_id: str
    org_id: str
    student_id: str      # có thể rỗng nếu query không liên quan student cụ thể

    # === 3. CLASSIFICATION — agent hiểu query muốn gì ===
    # PHỎNG VẤN: "Tại sao tách intent ra riêng thay vì để LLM tự quyết?"
    # → Explicit intent = dễ test, dễ audit, dễ thêm logic theo intent.
    intent: str           # investigation / lead_scoring / support_qa / report_generation / action
    risk_level: str       # low / medium / high

    # === 4. PERMISSIONS — kiểm soát quyền truy cập ===
    # Dict chứa kết quả permission check, ví dụ: {"allowed": True, "reason": "..."}
    permissions: dict[str, Any]

    # === 5. PLANNING — agent lập kế hoạch hành động ===
    # List các tool cần gọi, mỗi item là dict: {"tool": "get_student_profile", "args": {...}}
    plan: list[dict[str, Any]]
    current_step: int     # index của tool đang chạy trong plan

    # === 6. EXECUTION — kết quả chạy tools ===
    # Mỗi tool_result: {"tool": "...", "result": {...}, "latency_ms": 42, "success": True}
    tool_results: list[dict[str, Any]]
    # Evidence: dữ liệu đã tổng hợp từ tool_results, sẵn sàng cho decision
    evidence: list[dict[str, Any]]

    # === 7. HUMAN-IN-THE-LOOP — kiểm soát hành động rủi ro ===
    # PHỎNG VẤN: "Tại sao cần human approval trong AI system?"
    # → AI có thể sai. Với hành động rủi ro cao (gửi email, tạo task),
    #   human review TRƯỚC khi thực hiện = giảm thiểu sai sót.
    pending_action: dict[str, Any] | None   # action đang chờ approve
    approval_status: str                     # none / pending / approved / rejected

    # === 8. OUTPUT — kết quả cuối cùng ===
    final_answer: str
    errors: list[dict[str, Any]]  # mỗi error: {"step": "...", "message": "...", "timestamp": ...}

    # === 9. STREAMING — events cho SSE real-time ===
    # Mỗi event tương ứng 1 StepEvent, gửi real-time về frontend qua SSE
    events: list[dict[str, Any]]

    # === 10. SIMULATION & TIMING ===
    simulate_failure: str              # none / tool_timeout / permission_denied / ...
    timestamps: dict[str, float]       # {"start": 1234.5, "check_permission_end": 1235.1, ...}
