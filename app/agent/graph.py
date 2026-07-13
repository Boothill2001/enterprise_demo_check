"""
LangGraph Agent Pipeline — Bộ não điều phối toàn bộ hệ thống.

WHY LangGraph?
- LangGraph = state machine cho AI agents. Mỗi node = 1 bước xử lý.
- So với LangChain Agent (ReAct loop): LangGraph cho phép KIỂM SOÁT
  flow chính xác — biết trước agent sẽ đi qua những node nào.
- Enterprise cần: predictable, auditable, debuggable.

PHỎNG VẤN: "So sánh LangGraph vs LangChain Agent vs CrewAI?"
→ LangChain Agent (ReAct): Linh hoạt, nhưng unpredictable. Agent tự chọn
  tool tiếp theo → khó audit, khó estimate cost.
→ CrewAI: Multi-agent framework. Tốt cho nhiều agents cộng tác,
  nhưng overhead cao cho single-agent use case.
→ LangGraph: Graph-based, deterministic flow, conditional routing.
  Best for enterprise: transparent, auditable, testable.
  → Chọn LangGraph vì ta cần KIỂM SOÁT agent, không để agent tự do.

FLOW CỦA PIPELINE:
┌─────────────────┐
│ check_permission │
└────────┬────────┘
         │ allowed?
    ┌────┴────┐
    │ YES     │ NO → generate_response (error)
    ▼         │
┌──────────────┐
│classify_intent│
└──────┬───────┘
       ▼
┌─────────────┐
│classify_risk │
└──────┬──────┘
       ▼
┌───────────┐
│create_plan │
└──────┬────┘
       ▼
┌─────────────┐
│execute_tools │
└──────┬──────┘
       ▼
┌──────────────────┐
│aggregate_evidence │
└──────┬───────────┘
       ▼
┌──────────────┐
│decision_gate  │
└──────┬───────┘
       │ needs_approval?
  ┌────┴────┐
  │ YES     │ NO
  ▼         │
┌──────────────────┐  │
│wait_for_approval  │  │
└──────┬───────────┘  │
       ▼              │
┌───────────────┐     │
│execute_action  │     │
└──────┬────────┘     │
       │              │
       └──────┬───────┘
              ▼
    ┌──────────────────┐
    │generate_response  │
    └──────┬───────────┘
           ▼
          END
"""

import asyncio
import time
import uuid
from collections import defaultdict
from typing import Any, AsyncGenerator

from langgraph.graph import END, StateGraph

from app.agent.state import AgentState
from app.agent.nodes.check_permission import check_permission_node
from app.agent.nodes.classify_intent import classify_intent_node
from app.agent.nodes.classify_risk import classify_risk_node
from app.agent.nodes.create_plan import create_plan_node
from app.agent.nodes.execute_tools import execute_tools_node
from app.agent.nodes.aggregate_evidence import aggregate_evidence_node
from app.agent.nodes.decision_gate import decision_gate_node
from app.agent.nodes.wait_for_approval import wait_for_approval_node
from app.agent.nodes.execute_action import execute_action_node
from app.agent.nodes.generate_response import generate_response_node
from app.schemas.request import AgentRequest
from app.schemas.response import AgentResponse, StepEvent
from app.monitoring.metrics import record_run, record_tool_call, record_approval


# ============================================================
# IN-MEMORY EVENT STORE — cho SSE streaming
# ============================================================
# PHỎNG VẤN: "Tại sao dùng in-memory dict thay vì Redis?"
# → Demo/development: in-memory đủ nhanh, không cần setup Redis.
#   Production: PHẢI dùng Redis/Kafka vì:
#   1. Multiple server instances cần share event store
#   2. In-memory mất data khi restart
#   3. Redis Pub/Sub cho real-time streaming across instances
_event_store: dict[str, list[dict[str, Any]]] = defaultdict(list)
_event_complete: dict[str, bool] = {}


# ============================================================
# CONDITIONAL ROUTING FUNCTIONS
# ============================================================

def route_after_permission(state: AgentState) -> str:
    """
    Routing SAU check_permission node.

    Logic:
    - Permission allowed → tiếp tục classify_intent
    - Permission denied → nhảy thẳng generate_response (trả error)

    WHY conditional edge thay vì if/else trong node?
    → LangGraph conditional edges = GRAPH LOGIC rõ ràng.
      Nhìn graph definition biết ngay flow, không cần đọc code từng node.
      → Dễ audit, dễ vẽ diagram cho stakeholder.
    """
    permissions = state.get("permissions", {})
    if permissions.get("allowed", True):
        return "classify_intent"
    return "generate_response"


def route_after_decision(state: AgentState) -> str:
    """
    Routing SAU decision_gate node.

    Logic:
    - Cần approval → wait_for_approval → execute_action → generate_response
    - Không cần → nhảy thẳng generate_response

    PHỎNG VẤN: "Tại sao route thay vì skip node?"
    → Skip = node vẫn chạy nhưng làm gì đó minimal. Gây confusing.
      Route = node KHÔNG CHẠY nếu không cần. Clean flow.
    """
    approval_status = state.get("approval_status", "none")
    if approval_status == "pending":
        return "wait_for_approval"
    return "generate_response"


# ============================================================
# BUILD GRAPH
# ============================================================
# PHỎNG VẤN: "Giải thích graph construction step by step?"
# → 1. StateGraph(AgentState): tạo graph với state type
#   2. add_node(): thêm node (function xử lý)
#   3. set_entry_point(): node đầu tiên khi graph chạy
#   4. add_edge(): kết nối 2 nodes (A xong → chạy B)
#   5. add_conditional_edges(): routing dựa trên state
#   6. compile(): "đóng gói" graph, sẵn sàng chạy

graph = StateGraph(AgentState)

# --- Thêm tất cả nodes ---
graph.add_node("check_permission", check_permission_node)
graph.add_node("classify_intent", classify_intent_node)
graph.add_node("classify_risk", classify_risk_node)
graph.add_node("create_plan", create_plan_node)
graph.add_node("execute_tools", execute_tools_node)
graph.add_node("aggregate_evidence", aggregate_evidence_node)
graph.add_node("decision_gate", decision_gate_node)
graph.add_node("wait_for_approval", wait_for_approval_node)
graph.add_node("execute_action", execute_action_node)
graph.add_node("generate_response", generate_response_node)

# --- Entry point ---
graph.set_entry_point("check_permission")

# --- Conditional edges ---
# Sau check_permission: allowed → classify_intent, denied → generate_response
graph.add_conditional_edges(
    "check_permission",
    route_after_permission,
    {
        "classify_intent": "classify_intent",
        "generate_response": "generate_response",
    },
)

# --- Sequential edges (happy path) ---
graph.add_edge("classify_intent", "classify_risk")
graph.add_edge("classify_risk", "create_plan")
graph.add_edge("create_plan", "execute_tools")
graph.add_edge("execute_tools", "aggregate_evidence")
graph.add_edge("aggregate_evidence", "decision_gate")

# Sau decision_gate: cần approval → wait, không cần → generate_response
graph.add_conditional_edges(
    "decision_gate",
    route_after_decision,
    {
        "wait_for_approval": "wait_for_approval",
        "generate_response": "generate_response",
    },
)

# --- Approval flow edges ---
graph.add_edge("wait_for_approval", "execute_action")
graph.add_edge("execute_action", "generate_response")

# --- Terminal edge ---
graph.add_edge("generate_response", END)

# --- Compile graph ---
# PHỎNG VẤN: "compile() làm gì?"
# → Validate graph (check mọi node có reachable, không có cycles vô hạn),
#   rồi tạo runnable object. Sau compile, graph immutable.
compiled_graph = graph.compile()


# ============================================================
# PUBLIC API — được gọi bởi routes.py
# ============================================================

async def run_agent_graph(request: AgentRequest, run_id: str, trace_id: str) -> AgentResponse:
    """
    Entry point chính — chạy full agent pipeline.

    Flow:
    1. Build initial state từ AgentRequest
    2. Invoke compiled graph (synchronous — LangGraph chạy trong thread)
    3. Convert final state → AgentResponse
    4. Lưu events vào event store (cho SSE streaming)

    PHỎNG VẤN: "Tại sao dùng asyncio.to_thread?"
    → LangGraph invoke() là synchronous (blocking).
      FastAPI là async. Nếu gọi sync function trong async handler
      → block event loop → mọi request khác bị chờ.
      asyncio.to_thread() chạy sync function trong thread pool → không block.

    Args:
        request: AgentRequest từ API endpoint
        run_id: Unique ID cho lần chạy này
        trace_id: Trace ID cho distributed tracing

    Returns:
        AgentResponse với full results + events
    """
    start_time = time.time()

    # --- Build initial state ---
    initial_state: dict[str, Any] = {
        "run_id": run_id,
        "trace_id": trace_id,
        "query": request.query,
        "user_role": request.user_role.value,  # Enum → string
        "user_id": request.user_id,
        "org_id": request.org_id,
        "student_id": request.student_id or "",
        "intent": "",
        "risk_level": "",
        "permissions": {},
        "plan": [],
        "current_step": 0,
        "tool_results": [],
        "evidence": [],
        "pending_action": None,
        "approval_status": "none",
        "final_answer": "",
        "errors": [],
        "events": [],
        "simulate_failure": request.simulate_failure.value,
        "timestamps": {"start": start_time},
    }

    # --- Run graph ---
    # PHỎNG VẤN: "invoke() vs stream() trong LangGraph?"
    # → invoke(): chạy toàn bộ graph, trả final state. Đơn giản.
    #   stream(): yield state sau MỖI node. Tốt cho real-time updates.
    #   Ở đây: dùng invoke() vì ta emit events trong mỗi node rồi
    #   (events list trong state = equivalent của streaming).
    try:
        final_state = await asyncio.to_thread(
            compiled_graph.invoke, initial_state
        )
    except Exception as e:
        # Graph execution failed — trả error response
        return AgentResponse(
            run_id=run_id,
            trace_id=trace_id,
            status="failed",
            final_answer=f"Pipeline error: {str(e)}",
            error=str(e),
            total_latency_ms=round((time.time() - start_time) * 1000, 2),
        )

    # --- Lưu events vào store cho SSE ---
    events_raw = final_state.get("events", [])
    _event_store[run_id] = events_raw
    _event_complete[run_id] = True

    # --- Convert events sang StepEvent Pydantic models ---
    step_events: list[StepEvent] = []
    for evt in events_raw:
        try:
            step_events.append(StepEvent(
                step_id=evt.get("step_id", ""),
                step_name=evt.get("step_name", ""),
                status=evt.get("status", "completed"),
                input=evt.get("input", {}),
                output=evt.get("output", {}),
                latency_ms=evt.get("latency_ms", 0),
                retry_count=evt.get("retry_count", 0),
                error=evt.get("error"),
                explanation=evt.get("explanation", ""),
            ))
        except Exception:
            pass  # Skip malformed events

    # --- Determine overall status ---
    approval_status = final_state.get("approval_status", "none")
    has_errors = bool(final_state.get("errors"))
    permissions = final_state.get("permissions", {})

    if not permissions.get("allowed", True):
        status = "failed"
    elif has_errors and not final_state.get("final_answer"):
        status = "failed"
    elif approval_status == "pending":
        status = "pending_approval"
    else:
        status = "completed"

    # --- Record metrics ---
    total_latency = round((time.time() - start_time) * 1000, 2)
    error_type = None
    if not permissions.get("allowed", True):
        error_type = "permission_denied"
    elif has_errors:
        error_type = "pipeline_error"
    record_run(total_latency, status, error_type)

    for evt in events_raw:
        if evt.get("step_id") == "execute_tools":
            tool_outputs = evt.get("output", {})
            if isinstance(tool_outputs, dict):
                for tool_name, result in tool_outputs.items():
                    success = not (isinstance(result, dict) and result.get("error"))
                    record_tool_call(tool_name, success, evt.get("latency_ms", 0))

    if approval_status in ("approved", "rejected"):
        record_approval(approval_status)

    # --- Build response ---

    return AgentResponse(
        run_id=run_id,
        trace_id=trace_id,
        status=status,
        final_answer=final_state.get("final_answer", ""),
        intent=final_state.get("intent", ""),
        risk_level=final_state.get("risk_level", ""),
        events=step_events,
        total_latency_ms=total_latency,
        estimated_cost_usd=0.0,  # Mock mode = no cost
        approval_required=approval_status in ("pending", "approved"),
        approval_id=(final_state.get("pending_action") or {}).get("approval_id"),
        error=str(final_state.get("errors")) if has_errors else None,
    )


async def get_event_stream(run_id: str) -> AsyncGenerator[dict[str, Any], None]:
    """
    Async generator cho SSE streaming — yield events khi available.

    WHY async generator?
    → SSE (Server-Sent Events) cần stream data liên tục.
      Async generator = yield 1 event at a time → FastAPI StreamingResponse
      gửi ngay về client.

    Logic:
    1. Chờ events xuất hiện trong _event_store
    2. Yield từng event
    3. Khi _event_complete[run_id] = True → dừng

    PHỎNG VẤN: "Polling vs WebSocket vs SSE?"
    → Polling: client hỏi server liên tục. Simple nhưng lãng phí bandwidth.
      WebSocket: 2-way, low latency. Nhưng complex (connection management).
      SSE: 1-way (server → client), built on HTTP. Simple + efficient.
      → Chọn SSE vì chỉ cần server push, không cần client → server.
    """
    yielded = 0
    max_wait = 30  # seconds — timeout nếu không có events
    waited = 0.0

    while waited < max_wait:
        events = _event_store.get(run_id, [])

        # Yield events chưa gửi
        while yielded < len(events):
            yield events[yielded]
            yielded += 1

        # Check xong chưa
        if _event_complete.get(run_id, False) and yielded >= len(events):
            break

        # Chờ events mới
        await asyncio.sleep(0.1)
        waited += 0.1

    # Cleanup sau khi stream xong
    # Production: không cleanup ngay, giữ cho audit/replay
    # Demo: cleanup để không leak memory
    if run_id in _event_store and _event_complete.get(run_id):
        # Giữ lại 1 phút rồi cleanup (cho replay)
        async def _delayed_cleanup():
            await asyncio.sleep(60)
            _event_store.pop(run_id, None)
            _event_complete.pop(run_id, None)

        asyncio.create_task(_delayed_cleanup())
