"""
Support QA Tools — Đánh giá chất lượng hỗ trợ khách hàng.

WHY cần QA automation?
- Trung tâm có 45 tickets/tuần, manager không review hết thủ công.
- Agent phân tích transcript + metrics → chấm điểm tự động.
- Flag các cuộc gọi kém chất lượng để manager review.

PHỎNG VẤN: "QA scoring rule-based vs NLP?"
→ Rule-based: keyword matching cho greeting/empathy (đang dùng).
  NLP: sentiment analysis, intent classification (production).
  LLM: gọi GPT/Claude phân tích transcript (enterprise).
  Demo dùng rule-based để interviewer thấy logic rõ ràng.
"""

from app.tools.mock_data import CALL_TRANSCRIPTS, SUPPORT_TICKETS
from app.tools.registry import register_tool


@register_tool(
    name="get_support_ticket",
    description=(
        "Tra cuu phieu ho tro theo ticket_id. "
        "Tra ve: hoc vien, agent xu ly, van de, trang thai, "
        "thoi gian xu ly, diem hai long."
    ),
    risk_level="read_only",
    required_permission="view_ticket",
    input_schema={
        "type": "object",
        "properties": {
            "ticket_id": {
                "type": "string",
                "description": "Ma phieu ho tro, vi du: T001",
            }
        },
        "required": ["ticket_id"],
    },
)
def get_support_ticket(ticket_id: str) -> dict:
    """Tra cứu thông tin phiếu hỗ trợ."""
    ticket = SUPPORT_TICKETS.get(ticket_id)
    if not ticket:
        return {
            "found": False,
            "error": f"Khong tim thay phieu ho tro '{ticket_id}'",
            "suggestion": f"Cac ma ticket hop le: {list(SUPPORT_TICKETS.keys())}",
        }

    return {"found": True, **ticket}


@register_tool(
    name="get_call_transcript",
    description=(
        "Lay ban ghi cuoc goi ho tro. "
        "Tra ve noi dung hoi thoai giua agent va hoc vien. "
        "Dung de phan tich chat luong ho tro (QA scoring)."
    ),
    risk_level="read_only",
    required_permission="view_ticket",
    input_schema={
        "type": "object",
        "properties": {
            "ticket_id": {
                "type": "string",
                "description": "Ma phieu ho tro, vi du: T001",
            }
        },
        "required": ["ticket_id"],
    },
)
def get_call_transcript(ticket_id: str) -> dict:
    """Lấy bản ghi cuộc gọi hỗ trợ."""
    transcript = CALL_TRANSCRIPTS.get(ticket_id)
    if transcript is None:
        return {
            "found": False,
            "error": f"Khong co ban ghi cuoc goi cho ticket '{ticket_id}'",
        }

    return {
        "found": True,
        "ticket_id": ticket_id,
        "transcript": transcript,
        "word_count": len(transcript.split()),
        "line_count": len(transcript.strip().split("\n")),
    }


@register_tool(
    name="score_support_quality",
    description=(
        "Cham diem chat luong ho tro dua tren 4 tieu chi: "
        "chao hoi (greeting), giai quyet van de (resolution), "
        "thoi gian phan hoi (response_time), dong cam (empathy). "
        "Tra ve: diem tong (0-10), rubric chi tiet, flags, de xuat."
    ),
    risk_level="read_only",
    required_permission="view_ticket",
    input_schema={
        "type": "object",
        "properties": {
            "ticket_id": {
                "type": "string",
                "description": "Ma phieu ho tro, vi du: T001",
            }
        },
        "required": ["ticket_id"],
    },
)
def score_support_quality(ticket_id: str) -> dict:
    """
    Chấm điểm chất lượng hỗ trợ bằng 4 tiêu chí.

    WHY 4 tiêu chí?
    → Dựa trên tiêu chuẩn QA phổ biến trong call center:
      1) Greeting: ấn tượng đầu tiên
      2) Resolution: có giải quyết được không (quan trọng nhất)
      3) Response time: khách hàng chờ lâu = không hài lòng
      4) Empathy: thể hiện sự quan tâm

    PHỎNG VẤN: "Scoring này có bias không?"
    → Có! Keyword matching thiếu context.
      Production dùng NLP/LLM để phân tích ngữ cảnh chính xác hơn.
    """
    ticket = SUPPORT_TICKETS.get(ticket_id)
    if not ticket:
        return {
            "found": False,
            "error": f"Khong tim thay ticket '{ticket_id}'",
        }

    transcript = CALL_TRANSCRIPTS.get(ticket_id, "")

    # --- Rubric 1: Greeting Score (0-10) ---
    greeting_score = _score_greeting(transcript)

    # --- Rubric 2: Resolution Score (0-10) ---
    resolution_score = _score_resolution(ticket)

    # --- Rubric 3: Response Time Score (0-10) ---
    response_time_score = _score_response_time(ticket)

    # --- Rubric 4: Empathy Score (0-10) ---
    empathy_score = _score_empathy(transcript)

    # Tính điểm tổng (weighted average)
    # Resolution quan trọng nhất (35%), sau đó response_time (25%),
    # empathy (20%), greeting (20%)
    rubric = {
        "greeting": {
            "score": greeting_score,
            "weight": 0.20,
            "weighted": round(greeting_score * 0.20, 1),
        },
        "resolution": {
            "score": resolution_score,
            "weight": 0.35,
            "weighted": round(resolution_score * 0.35, 1),
        },
        "response_time": {
            "score": response_time_score,
            "weight": 0.25,
            "weighted": round(response_time_score * 0.25, 1),
        },
        "empathy": {
            "score": empathy_score,
            "weight": 0.20,
            "weighted": round(empathy_score * 0.20, 1),
        },
    }

    overall_score = round(
        sum(r["weighted"] for r in rubric.values()), 1
    )

    # Flags — vấn đề cần chú ý
    flags: list[str] = []
    if greeting_score < 5:
        flags.append("Agent khong chao hoi dung quy cach")
    if resolution_score < 5:
        flags.append("Van de CHUA duoc giai quyet")
    if response_time_score < 5:
        flags.append("Thoi gian xu ly QUA LAU")
    if empathy_score < 5:
        flags.append("Agent thieu su dong cam")
    if ticket.get("satisfaction_score") and ticket["satisfaction_score"] <= 2:
        flags.append("Hoc vien KHONG hai long (satisfaction <= 2)")

    # Recommendation
    if overall_score >= 8:
        recommendation = "XUAT SAC. De xuat: khen thuong agent."
    elif overall_score >= 6:
        recommendation = "DAT YEU CAU. Tiep tuc theo doi."
    elif overall_score >= 4:
        recommendation = "CAN CAI THIEN. De xuat: coaching 1-on-1 cho agent."
    else:
        recommendation = "KHONG DAT. De xuat: dao tao lai agent. Escalate len manager."

    return {
        "found": True,
        "ticket_id": ticket_id,
        "agent_name": ticket.get("agent_name", "unknown"),
        "overall_score": overall_score,
        "rubric": rubric,
        "flags": flags,
        "recommendation": recommendation,
        "satisfaction_score": ticket.get("satisfaction_score"),
        "quality_threshold": 7.0,
        "meets_threshold": overall_score >= 7.0,
    }


def _score_greeting(transcript: str) -> float:
    """
    Chấm điểm chào hỏi dựa trên keyword matching.

    Keywords tích cực: "xin chao", "em co the giup", "chao"
    Keywords tiêu cực: bắt đầu không chào → điểm thấp
    """
    if not transcript:
        return 5.0  # Không có transcript → điểm trung bình

    transcript_lower = transcript.lower()
    score = 5.0  # Base score

    # Tìm keywords tích cực
    positive_keywords = ["xin chao", "em co the giup", "chao anh", "chao chi", "chao em"]
    for kw in positive_keywords:
        if kw in transcript_lower:
            score += 1.5

    # Kết thúc lịch sự
    closing_keywords = ["chuc", "cam on", "lien he", "ho tro them"]
    for kw in closing_keywords:
        if kw in transcript_lower:
            score += 0.5

    return min(score, 10.0)


def _score_resolution(ticket: dict) -> float:
    """
    Chấm điểm giải quyết vấn đề.

    Resolved = điểm cao. Open = điểm thấp. Satisfaction ảnh hưởng thêm.
    """
    score = 5.0

    if ticket["status"] == "resolved":
        score += 3.0
    elif ticket["status"] == "open":
        score -= 2.0

    # Satisfaction score ảnh hưởng
    satisfaction = ticket.get("satisfaction_score")
    if satisfaction is not None:
        if satisfaction >= 4:
            score += 2.0
        elif satisfaction >= 3:
            score += 1.0
        elif satisfaction <= 2:
            score -= 1.0

    return max(0.0, min(score, 10.0))


def _score_response_time(ticket: dict) -> float:
    """
    Chấm điểm thời gian phản hồi.

    < 1 giờ: 10/10 (xuất sắc)
    1-4 giờ: 7-9/10 (tốt)
    > 4 giờ: giảm dần
    """
    resolution_time = ticket.get("resolution_time_hours")
    if resolution_time is None:
        # Ticket chưa resolve — tính từ created_at đến giờ
        return 4.0  # Penalty vì chưa xử lý xong

    if resolution_time <= 0.5:
        return 10.0
    elif resolution_time <= 1:
        return 9.0
    elif resolution_time <= 2:
        return 8.0
    elif resolution_time <= 4:
        return 7.0
    elif resolution_time <= 8:
        return 5.0
    else:
        return max(2.0, 10.0 - resolution_time)


def _score_empathy(transcript: str) -> float:
    """
    Chấm điểm sự đồng cảm dựa trên keyword matching.

    WHY keyword matching thay vì sentiment analysis?
    → Demo đơn giản. Production dùng NLP model.

    Keywords đồng cảm: "em hieu", "xin loi", "em biet", "de em giup"
    """
    if not transcript:
        return 5.0

    transcript_lower = transcript.lower()
    score = 5.0

    empathy_keywords = [
        "em hieu", "em biet", "de em", "xin loi", "rat tiec",
        "em se", "giup", "ho tro", "nhanh nhat co the",
    ]
    for kw in empathy_keywords:
        if kw in transcript_lower:
            score += 0.8

    # Penalty nếu transcript quá ngắn (agent không nói nhiều)
    if len(transcript) < 100:
        score -= 1.0

    return max(0.0, min(score, 10.0))
