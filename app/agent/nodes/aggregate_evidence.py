"""
Node: aggregate_evidence — Tổng hợp kết quả từ tất cả tools thành evidence.

WHY cần aggregate riêng?
- Tool results là RAW data — mỗi tool trả format khác nhau.
- Evidence là STRUCTURED data — chuẩn hóa để decision node dùng.
- Tách aggregate ra riêng = dễ thay đổi logic tổng hợp mà không ảnh hưởng execution.

PHỎNG VẤN: "Evidence-based decision making trong AI system là gì?"
→ Agent KHÔNG đoán. Mọi quyết định phải dựa trên evidence (data từ tools).
  Nếu không đủ evidence → báo cho human thay vì tự suy đoán.
  → Giảm hallucination, tăng trust.
"""

import time
from typing import Any

from app.agent.state import AgentState


def aggregate_evidence_node(state: AgentState) -> dict[str, Any]:
    """
    Tổng hợp tool_results thành evidence list.

    Logic:
    1. Lọc tool_results thành công
    2. Mỗi result → 1 evidence item với source, data, reliability
    3. Tính confidence score dựa trên số tools thành công / tổng tools
    4. Emit StepEvent

    PHỎNG VẤN: "Reliability score dùng để làm gì?"
    → Khi generate final response, evidence có reliability thấp sẽ được
      ghi chú "data may be incomplete" → user biết mức tin cậy.
    """
    start = time.time()

    tool_results = state.get("tool_results", [])
    evidence: list[dict[str, Any]] = []

    total_tools = len(tool_results)
    success_tools = 0

    for result_item in tool_results:
        tool_name = result_item.get("tool", "unknown")
        success = result_item.get("success", False)
        result_data = result_item.get("result", {})

        if success:
            success_tools += 1
            evidence.append({
                "source": tool_name,
                "data": result_data,
                "reliability": "high",  # Tool succeeded → data đáng tin
                "timestamp": time.time(),
            })
        else:
            # Vẫn ghi evidence cho failed tools — để response biết data thiếu
            evidence.append({
                "source": tool_name,
                "data": {"error": result_data.get("error", "Unknown error")},
                "reliability": "none",  # Tool failed → không có data
                "timestamp": time.time(),
            })

    # Confidence score: tỷ lệ tools thành công
    # WHY: Nếu 3/4 tools succeed → confidence = 0.75 → "mostly reliable"
    # Nếu 1/4 tools succeed → confidence = 0.25 → "unreliable, cần kiểm tra thêm"
    confidence = round(success_tools / max(total_tools, 1), 2)

    latency_ms = round((time.time() - start) * 1000, 2)

    event = {
        "step_id": "aggregate_evidence",
        "step_name": "Evidence Aggregation",
        "status": "completed",
        "input": {"total_tool_results": total_tools},
        "output": {
            "evidence_count": len(evidence),
            "reliable_count": success_tools,
            "confidence": confidence,
        },
        "latency_ms": latency_ms,
        "retry_count": 0,
        "error": None,
        "explanation": (
            f"Tổng hợp {len(evidence)} evidence items từ {total_tools} tools. "
            f"Confidence = {confidence:.0%} ({success_tools}/{total_tools} tools thành công). "
            + ("Đủ data để ra quyết định." if confidence >= 0.5 else "CẢNH BÁO: Data không đủ, cần human review.")
        ),
    }

    timestamps = dict(state.get("timestamps", {}))
    timestamps["aggregate_evidence_end"] = time.time()

    existing_events = list(state.get("events", []))
    existing_events.append(event)

    return {
        "evidence": evidence,
        "events": existing_events,
        "timestamps": timestamps,
    }
