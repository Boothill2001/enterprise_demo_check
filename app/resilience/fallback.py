"""
Fallback responses — response mặc định khi hệ thống lỗi.

WHY fallback?
→ Thà trả lời "tôi không biết" còn hơn không trả lời gì.
  User biết hệ thống đang có vấn đề + biết phải làm gì tiếp.

PHỎNG VẤN: "Graceful degradation là gì?"
→ Khi 1 phần hệ thống fail, các phần khác VẪN HOẠT ĐỘNG.
  Ví dụ: tool lấy progress history fail → agent vẫn trả lời
  dựa trên data đã có, + thông báo "thiếu data progress".

  Ngược lại với "ungraceful degradation":
  tool fail → exception → 500 Internal Server Error → user thấy trang trắng.

PHỎNG VẤN: "Fallback response nên chứa gì?"
→ 1. Acknowledge lỗi — "hệ thống đang gặp sự cố".
   2. Hướng dẫn — "vui lòng thử lại sau hoặc liên hệ support".
   3. Không tiết lộ internal details — không show stack trace cho user.
"""

from typing import Optional


# ---------------------------------------------------------------------------
# Fallback responses theo intent
# WHY dict? O(1) lookup. Mỗi intent có response phù hợp.
# ---------------------------------------------------------------------------
FALLBACK_RESPONSES: dict[str, str] = {
    "investigation": (
        "Xin lỗi, hệ thống đang gặp sự cố khi phân tích dữ liệu. "
        "Vui lòng thử lại sau hoặc liên hệ support trực tiếp."
    ),
    "lead_scoring": (
        "Không thể tính điểm lead lúc này. "
        "Vui lòng thử lại sau hoặc tham khảo bảng scoring thủ công."
    ),
    "student_progress": (
        "Không thể truy xuất dữ liệu tiến độ học viên. "
        "Vui lòng kiểm tra lại sau hoặc xem báo cáo trên dashboard."
    ),
    "policy_lookup": (
        "Không thể tra cứu chính sách lúc này. "
        "Vui lòng liên hệ bộ phận quản lý để được hỗ trợ trực tiếp."
    ),
    "escalation": (
        "Không thể thực hiện escalation tự động lúc này. "
        "Vui lòng gửi yêu cầu escalation thủ công qua hệ thống ticket."
    ),
    "reporting": (
        "Không thể tạo báo cáo lúc này. "
        "Vui lòng thử lại sau hoặc sử dụng báo cáo gần nhất đã có."
    ),
    "general": (
        "Xin lỗi, hệ thống tạm thời không thể xử lý yêu cầu của bạn. "
        "Vui lòng thử lại sau ít phút."
    ),
}


def get_fallback_response(intent: str, error: str = "") -> dict:
    """
    Trả về response mặc định khi hệ thống lỗi.

    Parameters:
        intent: loại yêu cầu (investigation, lead_scoring, v.v.)
        error: mô tả lỗi (internal, KHÔNG show cho user)

    Returns:
        dict với format giống AgentResponse để frontend xử lý thống nhất.

    WHY trả dict giống AgentResponse?
    → Frontend không cần biết đây là fallback hay response thật.
      Cùng format = cùng UI component = ít code frontend hơn.
    """
    # Lấy message phù hợp với intent, hoặc dùng "general" nếu không tìm thấy
    message = FALLBACK_RESPONSES.get(intent, FALLBACK_RESPONSES["general"])

    return {
        "status": "fallback",
        "final_answer": message,
        "intent": intent,
        "is_fallback": True,
        "error_summary": error if error else "Service temporarily unavailable",
        # Metadata giúp monitoring biết đây là fallback
        "metadata": {
            "fallback_reason": error or "unknown",
            "original_intent": intent,
        },
    }


def get_tool_fallback(tool_name: str, error: str = "") -> dict:
    """
    Fallback response cho 1 tool call cụ thể.

    WHY tách tool fallback?
    → Khi 1 tool fail, agent có thể tiếp tục với data từ tools khác.
      Fallback cho tool = partial result thay vì abort toàn bộ run.
    """
    return {
        "tool": tool_name,
        "success": False,
        "is_fallback": True,
        "data": None,
        "error": error or f"Tool '{tool_name}' tạm thời không khả dụng",
        "suggestion": "Kết quả có thể không đầy đủ do thiếu dữ liệu từ tool này.",
    }
