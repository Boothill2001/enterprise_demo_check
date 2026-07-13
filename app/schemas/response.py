"""
Response schemas — định nghĩa data đi RA khỏi hệ thống.

WHY response schema?
- Client (frontend) biết CHÍNH XÁC response có những field nào.
- Nếu backend thay đổi response mà không cập nhật schema → Pydantic báo lỗi
  ngay lập tức thay vì frontend bị crash lúc runtime.

PHỎNG VẤN: "API contract là gì?"
→ Là thỏa thuận giữa backend và frontend về format data.
  Request schema = "frontend gửi gì", Response schema = "backend trả gì".
"""

from typing import Any, Optional

from pydantic import BaseModel, Field


class StepEvent(BaseModel):
    """
    1 bước trong quá trình agent xử lý.
    Mỗi node trong LangGraph emit 1 StepEvent.

    Ví dụ:
    {
        "step_id": "check_permission",
        "step_name": "Permission Check",
        "status": "completed",
        "input": {"user_role": "support", "org_id": "org_001"},
        "output": {"allowed": true},
        "latency_ms": 12,
        "explanation": "Kiểm tra user có quyền truy cập data này không"
    }
    """
    step_id: str
    step_name: str
    status: str = Field(description="completed | failed | skipped | waiting_approval")
    input_data: dict[str, Any] = Field(default_factory=dict, alias="input")
    output_data: dict[str, Any] = Field(default_factory=dict, alias="output")
    latency_ms: float = 0
    retry_count: int = 0
    error: Optional[str] = None
    explanation: str = ""

    model_config = {"populate_by_name": True}


class AgentResponse(BaseModel):
    """
    Response cuối cùng từ agent.

    Bao gồm:
    - final_answer: câu trả lời cho user
    - events: danh sách TẤT CẢ steps đã chạy (để frontend render timeline)
    - metadata: run_id, latency, cost (để monitoring)
    """
    run_id: str
    trace_id: str
    status: str = Field(description="completed | failed | pending_approval")
    final_answer: str = ""
    intent: str = ""
    risk_level: str = ""
    events: list[StepEvent] = Field(default_factory=list)
    total_latency_ms: float = 0
    estimated_cost_usd: float = 0
    approval_required: bool = False
    approval_id: Optional[str] = None
    error: Optional[str] = None


class ApprovalItem(BaseModel):
    """1 action đang chờ human approve."""
    approval_id: str
    run_id: str
    query: str
    user_id: str
    user_role: str
    proposed_action: dict[str, Any]
    risk_level: str
    reason: str
    evidence: list[dict[str, Any]] = Field(default_factory=list)
    status: str = "pending"
    created_at: str = ""


class MetricsSummary(BaseModel):
    """Tổng hợp metrics cho monitoring dashboard."""
    total_runs: int = 0
    success_rate: float = 0.0
    avg_latency_ms: float = 0.0
    p50_latency_ms: float = 0.0
    p95_latency_ms: float = 0.0
    error_rate: float = 0.0
    approval_rate: float = 0.0
    tool_success_rate: float = 0.0
    circuit_breaker_trips: int = 0
