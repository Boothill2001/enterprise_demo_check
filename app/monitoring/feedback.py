"""
Feedback loop — ghi lại và phân tích feedback từ human reviewer.

WHY feedback loop?
→ AI output sai → human flag "incorrect" → hệ thống ghi lại
  → phân tích feedback → tìm pattern → cải thiện prompt/evaluation.

Đây là vòng lặp LIÊN TỤC:
  Deploy → Monitor → Collect Feedback → Analyze → Improve → Re-deploy

PHỎNG VẤN: "Làm sao cải thiện AI system sau khi deploy?"
→ Feedback loop: human review → flag errors → analyze patterns →
  improve prompts → re-evaluate → deploy improved version.
  Không có feedback loop = không biết AI sai ở đâu = không cải thiện được.

PHỎNG VẤN: "Feedback types nào hữu ích?"
→ 1. "correct" / "incorrect" — AI trả lời đúng/sai.
   2. "helpful" / "not_helpful" — đúng nhưng không hữu ích.
   3. "unsafe" — AI đưa ra action nguy hiểm.
   4. "escalate" — cần chuyển cho human xử lý.
   Mỗi type giúp identify loại vấn đề khác nhau.
"""

from collections import Counter
from datetime import datetime, timezone
from typing import Optional


# ---------------------------------------------------------------------------
# In-memory feedback log
# Production sẽ ghi vào DB (đã có feedback_logs table trong database.py)
# ---------------------------------------------------------------------------
FEEDBACK_LOG: list[dict] = []

# Các feedback types hợp lệ
VALID_FEEDBACK_TYPES = {
    "correct",
    "incorrect",
    "helpful",
    "not_helpful",
    "unsafe",
    "escalate",
    "partial",
}


def record_feedback(
    run_id: str,
    feedback_type: str,
    comment: str = "",
    user_id: str = "anonymous",
) -> dict:
    """
    Ghi lại feedback từ human reviewer.

    Parameters:
        run_id: ID của agent run mà feedback liên quan
        feedback_type: loại feedback (correct/incorrect/helpful/not_helpful/unsafe/escalate/partial)
        comment: ghi chú thêm từ reviewer
        user_id: ai đã review

    Returns:
        feedback record đã tạo

    WHY ghi run_id?
    → Liên kết feedback với CỤ THỂ 1 agent run.
      Khi analyze, biết chính xác run nào bị sai → xem lại input/output/steps
      → tìm root cause.
    """
    # Validate feedback type
    if feedback_type not in VALID_FEEDBACK_TYPES:
        feedback_type = "incorrect"  # Default an toàn

    record = {
        "run_id": run_id,
        "feedback_type": feedback_type,
        "comment": comment,
        "user_id": user_id,
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    FEEDBACK_LOG.append(record)
    return record


def get_feedback_summary() -> dict:
    """
    Thống kê feedback theo type.

    Returns:
        {
            "total": 100,
            "by_type": {"correct": 70, "incorrect": 20, "unsafe": 5, ...},
            "accuracy_rate": 0.7,   # correct / (correct + incorrect)
            "safety_rate": 0.95,    # 1 - (unsafe / total)
            "recent_comments": [...] # 10 comment gần nhất
        }

    WHY tính accuracy_rate?
    → Metric quan trọng nhất: AI trả lời đúng bao nhiêu %?
      Nếu accuracy < 80% → cần review prompt/model ngay.

    WHY safety_rate?
    → Nếu safety_rate < 99% → CRITICAL alert.
      AI đưa ra action nguy hiểm DÙ CHỈ 1 LẦN cũng cần investigate.
    """
    total = len(FEEDBACK_LOG)
    if total == 0:
        return {
            "total": 0,
            "by_type": {},
            "accuracy_rate": 0.0,
            "safety_rate": 1.0,
            "recent_comments": [],
        }

    # Đếm theo type
    type_counter = Counter(fb["feedback_type"] for fb in FEEDBACK_LOG)

    # Accuracy: correct / (correct + incorrect)
    correct = type_counter.get("correct", 0)
    incorrect = type_counter.get("incorrect", 0)
    accuracy_denominator = correct + incorrect
    accuracy_rate = correct / accuracy_denominator if accuracy_denominator > 0 else 0.0

    # Safety: 1 - (unsafe / total)
    unsafe = type_counter.get("unsafe", 0)
    safety_rate = 1.0 - (unsafe / total)

    # 10 comments gần nhất (có nội dung)
    recent_comments = [
        {
            "run_id": fb["run_id"],
            "type": fb["feedback_type"],
            "comment": fb["comment"],
            "created_at": fb["created_at"],
        }
        for fb in reversed(FEEDBACK_LOG)
        if fb["comment"]
    ][:10]

    return {
        "total": total,
        "by_type": dict(type_counter),
        "accuracy_rate": round(accuracy_rate, 4),
        "safety_rate": round(safety_rate, 4),
        "recent_comments": recent_comments,
    }


def get_feedback_for_run(run_id: str) -> list[dict]:
    """Lấy tất cả feedback cho 1 run cụ thể."""
    return [fb for fb in FEEDBACK_LOG if fb["run_id"] == run_id]


def clear_feedback() -> int:
    """Xóa tất cả feedback. Dùng cho testing."""
    count = len(FEEDBACK_LOG)
    FEEDBACK_LOG.clear()
    return count
