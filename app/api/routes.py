"""
API Routes — tất cả endpoints của hệ thống.

FLOW: Frontend gửi request → FastAPI nhận → validate bằng Pydantic
→ chạy agent → trả response.

PHỎNG VẤN: "Giải thích 1 request đi từ frontend đến backend như thế nào?"
→ 1. Frontend POST JSON đến /api/run
  2. FastAPI parse JSON thành AgentRequest object
  3. Pydantic validate mọi field (type, min_length, enum...)
  4. Nếu invalid → trả 422 Unprocessable Entity ngay
  5. Nếu valid → gọi agent xử lý → trả AgentResponse
"""

import json
import time
import uuid
from typing import Any

from fastapi import APIRouter, HTTPException
from fastapi.responses import StreamingResponse

from app.schemas.request import AgentRequest
from app.schemas.response import AgentResponse, ApprovalItem, MetricsSummary, StepEvent

router = APIRouter(prefix="/api", tags=["agent"])


@router.post("/run", response_model=AgentResponse)
async def run_agent(request: AgentRequest) -> AgentResponse:
    """
    Endpoint chính — nhận query, chạy agent, trả kết quả.

    Đây là nơi MỌI THỨ bắt đầu. Khi user click "Run Agent" trên UI,
    frontend gửi POST request đến endpoint này.
    """
    run_id = f"run_{uuid.uuid4().hex[:8]}"
    trace_id = f"trace_{uuid.uuid4().hex[:12]}"
    start_time = time.time()

    from app.agent.graph import run_agent_graph
    result = await run_agent_graph(request, run_id, trace_id)

    total_latency = (time.time() - start_time) * 1000
    result.total_latency_ms = round(total_latency, 2)

    from app.monitoring.metrics import metrics_collector as mc
    error_type = None
    if result.status == "failed":
        error_type = "pipeline_error"
    mc.record_run(total_latency, result.status, error_type)

    return result


@router.get("/run/{run_id}/stream")
async def stream_agent(run_id: str):
    """
    SSE endpoint — stream các steps real-time về frontend.

    WHY SSE?
    Frontend subscribe vào endpoint này TRƯỚC khi gọi /api/run.
    Khi agent chạy, mỗi node emit 1 event → frontend nhận và render
    step card ngay lập tức, không cần chờ agent chạy xong.
    """
    from app.agent.graph import get_event_stream

    async def event_generator():
        async for event in get_event_stream(run_id):
            yield f"event: step\ndata: {json.dumps(event)}\n\n"
        yield f"event: done\ndata: {{}}\n\n"

    return StreamingResponse(
        event_generator(),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "Connection": "keep-alive",
            "X-Accel-Buffering": "no",
        },
    )


# === Approval endpoints (Phase 4 sẽ implement đầy đủ) ===

@router.get("/approvals", response_model=list[ApprovalItem])
async def get_pending_approvals():
    """Lấy danh sách actions đang chờ approve."""
    from app.hitl.approval import get_pending
    return get_pending()


@router.post("/approvals/{approval_id}/approve")
async def approve_action(approval_id: str) -> dict[str, Any]:
    """Human approve 1 action."""
    from app.hitl.approval import approve
    result = await approve(approval_id)
    if not result:
        raise HTTPException(status_code=404, detail="Approval not found")
    return {"status": "approved", "approval_id": approval_id}


@router.post("/approvals/{approval_id}/reject")
async def reject_action(approval_id: str, reason: str = "") -> dict[str, Any]:
    """Human reject 1 action."""
    from app.hitl.approval import reject
    result = await reject(approval_id, reason)
    if not result:
        raise HTTPException(status_code=404, detail="Approval not found")
    return {"status": "rejected", "approval_id": approval_id}


# === Monitoring endpoints (Phase 5 sẽ implement đầy đủ) ===

@router.get("/metrics", response_model=MetricsSummary)
async def get_metrics():
    """Trả về metrics tổng hợp cho monitoring dashboard."""
    from app.monitoring.metrics import metrics_collector as mc
    return mc.get_summary()


@router.get("/runs")
async def get_runs(limit: int = 50):
    """Lấy danh sách các lần chạy gần nhất."""
    from app.audit.logger import get_recent_runs
    return get_recent_runs(limit)


@router.get("/runs/{run_id}")
async def get_run_detail(run_id: str):
    """Lấy chi tiết 1 lần chạy (full timeline + audit log)."""
    from app.audit.logger import get_run_detail
    result = get_run_detail(run_id)
    if not result:
        raise HTTPException(status_code=404, detail="Run not found")
    return result


# === Webhook endpoints (Phase 4 sẽ implement đầy đủ) ===

@router.post("/webhooks/receive")
async def receive_webhook(payload: dict[str, Any]):
    """
    Nhận webhook từ hệ thống bên ngoài.

    Ví dụ: CRM gửi webhook khi lead status thay đổi.
    """
    from app.webhooks.handlers import handle_incoming_webhook
    return await handle_incoming_webhook(payload)


# === Feedback endpoint (Phase 5) ===

@router.post("/feedback")
async def submit_feedback(run_id: str, feedback_type: str, comment: str = ""):
    """
    Human reviewer flag output sai → feed back vào hệ thống.

    PHỎNG VẤN: "Feedback loop là gì?"
    → Khi human thấy AI trả lời sai, họ flag → hệ thống ghi lại →
      dùng để cải thiện prompt / evaluation pipeline.
    """
    from app.monitoring.feedback import record_feedback
    record_feedback(run_id, feedback_type, comment)
    return {"status": "recorded"}


# === Health check ===

@router.get("/health")
async def health_check():
    """
    Health check endpoint cho Docker / load balancer.

    PHỎNG VẤN: "Tại sao cần health check?"
    → Docker/K8s dùng health check để biết container có healthy không.
      Nếu unhealthy → tự restart. Giữ uptime 99%+.
    """
    return {"status": "healthy", "service": "ai-ops-platform"}
