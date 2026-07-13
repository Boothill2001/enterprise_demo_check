"""
Student Tools — Công cụ tra cứu và phân tích học viên.

WHY tách riêng file cho student tools?
- Single Responsibility: mỗi file chịu trách nhiệm 1 domain.
- Khi import file này, @register_tool tự đăng ký vào registry.
- Dễ test riêng: pytest test_student.py

PHỎNG VẤN: "Churn prediction rule-based vs ML?"
→ Rule-based: transparent, dễ explain cho business, nhanh deploy.
  ML: accurate hơn nhưng cần data, training, monitoring pipeline.
  Trong demo này dùng rule-based để interviewer thấy logic rõ ràng.
"""

from datetime import datetime

from app.tools.mock_data import PROGRESS_HISTORY, STUDENTS
from app.tools.registry import register_tool


# ============================================================================
# get_student_profile — Tra cứu thông tin học viên
# ============================================================================
@register_tool(
    name="get_student_profile",
    description=(
        "Tra cuu thong tin hoc vien theo student_id. "
        "Tra ve: ten, email, trang thai, diem trung binh, ti le di hoc, "
        "tinh trang hoc phi. Dung khi can biet thong tin co ban cua hoc vien."
    ),
    risk_level="read_only",
    required_permission="view_student",
    input_schema={
        "type": "object",
        "properties": {
            "student_id": {
                "type": "string",
                "description": "Ma hoc vien, vi du: STU001",
            }
        },
        "required": ["student_id"],
    },
)
def get_student_profile(student_id: str) -> dict:
    """
    Tra cứu thông tin học viên.

    WHY trả về dict thay vì object?
    → LLM xử lý JSON/dict dễ hơn custom objects.
      Serialize/deserialize tự động.
    """
    student = STUDENTS.get(student_id)
    if not student:
        return {
            "found": False,
            "error": f"Khong tim thay hoc vien voi ma '{student_id}'",
            "suggestion": f"Cac ma hoc vien hop le: {list(STUDENTS.keys())}",
        }

    return {
        "found": True,
        **student,
    }


# ============================================================================
# get_progress_history — Lịch sử tiến độ học tập
# ============================================================================
@register_tool(
    name="get_progress_history",
    description=(
        "Lay lich su tien do hoc tap cua hoc vien. "
        "Tra ve danh sach cac bai hoc, bai tap, diem so, trang thai. "
        "Dung de phan tich xu huong hoc tap (trend) va phat hien anomaly."
    ),
    risk_level="read_only",
    required_permission="view_student",
    input_schema={
        "type": "object",
        "properties": {
            "student_id": {
                "type": "string",
                "description": "Ma hoc vien, vi du: STU001",
            }
        },
        "required": ["student_id"],
    },
)
def get_progress_history(student_id: str) -> dict:
    """
    Lấy lịch sử tiến độ.

    WHY trả thêm summary?
    → Agent không cần tự tính — data đã có sẵn tổng hợp.
      Giảm token usage khi LLM không phải "đọc" từng entry.
    """
    history = PROGRESS_HISTORY.get(student_id)
    if history is None:
        return {
            "found": False,
            "error": f"Khong co lich su tien do cho hoc vien '{student_id}'",
        }

    # Tính summary statistics
    scores = [e["score"] for e in history if e["score"] > 0]
    completed = [e for e in history if e["status"] == "completed"]
    late = [e for e in history if e["status"] == "late"]
    absent = [e for e in history if e["status"] == "absent"]

    # Phát hiện gap (khoảng trống không hoạt động)
    # WHY? Đây là signal quan trọng cho churn risk
    dates = sorted([datetime.strptime(e["date"], "%Y-%m-%d") for e in history])
    max_gap_days = 0
    if len(dates) >= 2:
        for i in range(1, len(dates)):
            gap = (dates[i] - dates[i - 1]).days
            if gap > max_gap_days:
                max_gap_days = gap

    # Tính gap từ entry cuối đến hôm nay
    last_entry_date = max(dates) if dates else None
    days_since_last_entry = (
        (datetime.now() - last_entry_date).days if last_entry_date else None
    )

    return {
        "found": True,
        "student_id": student_id,
        "entries": history,
        "summary": {
            "total_entries": len(history),
            "completed_count": len(completed),
            "late_count": len(late),
            "absent_count": len(absent),
            "avg_score": round(sum(scores) / len(scores), 1) if scores else 0,
            "min_score": min(scores) if scores else 0,
            "max_score": max(scores) if scores else 0,
            "score_trend": _calculate_trend(scores),
            "max_gap_days": max_gap_days,
            "days_since_last_entry": days_since_last_entry,
        },
    }


def _calculate_trend(scores: list[float]) -> str:
    """
    Tính xu hướng điểm số: improving / declining / stable.

    WHY simple approach (so sánh nửa đầu vs nửa sau)?
    → Đủ cho demo. Production dùng linear regression hoặc moving average.

    PHỎNG VẤN: "Trend detection có những cách nào?"
    → Simple: compare halves (dùng ở đây)
    → Medium: moving average crossover
    → Advanced: linear regression slope + significance test
    """
    if len(scores) < 3:
        return "insufficient_data"

    mid = len(scores) // 2
    first_half_avg = sum(scores[:mid]) / mid
    second_half_avg = sum(scores[mid:]) / (len(scores) - mid)

    diff = second_half_avg - first_half_avg
    if diff > 0.5:
        return "improving"
    elif diff < -0.5:
        return "declining"
    else:
        return "stable"


# ============================================================================
# get_churn_risk — Đánh giá rủi ro churn
# ============================================================================
@register_tool(
    name="get_churn_risk",
    description=(
        "Danh gia rui ro churn (nghi hoc) cua hoc vien dua tren nhieu tin hieu: "
        "so ngay khong hoat dong, ti le di hoc, diem trung binh, tinh trang hoc phi. "
        "Tra ve: risk_score (0-1), risk_level (low/medium/high), "
        "cac tin hieu chi tiet, va de xuat hanh dong."
    ),
    risk_level="read_only",
    required_permission="view_student",
    input_schema={
        "type": "object",
        "properties": {
            "student_id": {
                "type": "string",
                "description": "Ma hoc vien, vi du: STU001",
            }
        },
        "required": ["student_id"],
    },
)
def get_churn_risk(student_id: str) -> dict:
    """
    Tính churn risk score bằng weighted formula.

    WHY weighted scoring thay vì ML model?
    - Transparent: interviewer thấy RÕ tại sao score cao/thấp.
    - Explainable: business hiểu được logic.
    - No training data needed: rule-based chạy ngay.

    PHỎNG VẤN: "Weights lấy từ đâu?"
    → Từ domain experts (support team, mentor feedback).
      Production: A/B test hoặc tune bằng historical churn data.

    Weighted formula:
    - days_since_last_active: 0.30 (signal mạnh nhất — không hoạt động = sắp bỏ)
    - attendance_rate inverse: 0.25 (đi học ít = ít gắn kết)
    - avg_grade inverse: 0.20 (điểm thấp = khó theo kịp)
    - payment_status: 0.25 (nợ học phí = rào cản tài chính)
    """
    student = STUDENTS.get(student_id)
    if not student:
        return {
            "found": False,
            "error": f"Khong tim thay hoc vien '{student_id}'",
        }

    signals: list[dict] = []

    # --- Signal 1: Days since last active (weight: 0.30) ---
    last_active = datetime.strptime(student["last_active"], "%Y-%m-%d")
    days_inactive = (datetime.now() - last_active).days

    # Normalize: 0 ngày = 0.0 risk, >= 14 ngày = 1.0 risk
    inactive_score = min(days_inactive / 14.0, 1.0)
    signals.append({
        "signal": "days_inactive",
        "value": days_inactive,
        "normalized_score": round(inactive_score, 2),
        "weight": 0.30,
        "detail": f"Khong hoat dong {days_inactive} ngay (nguong: 5 ngay theo policy)",
    })

    # --- Signal 2: Attendance rate inverse (weight: 0.25) ---
    attendance = student["attendance_rate"]
    # Inverse: attendance 1.0 = risk 0.0, attendance 0.0 = risk 1.0
    attendance_risk = 1.0 - attendance
    signals.append({
        "signal": "attendance_rate",
        "value": attendance,
        "normalized_score": round(attendance_risk, 2),
        "weight": 0.25,
        "detail": f"Ti le di hoc: {attendance:.0%} (nguong: 80%)",
    })

    # --- Signal 3: Average grade inverse (weight: 0.20) ---
    avg_grade = student["avg_grade"]
    # Normalize: grade 10 = risk 0.0, grade 0 = risk 1.0
    grade_risk = 1.0 - (avg_grade / 10.0)
    signals.append({
        "signal": "avg_grade",
        "value": avg_grade,
        "normalized_score": round(grade_risk, 2),
        "weight": 0.20,
        "detail": f"Diem trung binh: {avg_grade}/10",
    })

    # --- Signal 4: Payment status (weight: 0.25) ---
    payment_map = {"paid": 0.0, "pending": 0.4, "overdue": 0.9, "suspended": 1.0}
    payment_status = student["payment_status"]
    payment_risk = payment_map.get(payment_status, 0.5)
    signals.append({
        "signal": "payment_status",
        "value": payment_status,
        "normalized_score": payment_risk,
        "weight": 0.25,
        "detail": f"Tinh trang hoc phi: {payment_status}",
    })

    # --- Tính weighted score ---
    risk_score = sum(s["normalized_score"] * s["weight"] for s in signals)
    risk_score = round(risk_score, 2)

    # Phân loại risk level
    if risk_score >= 0.7:
        risk_level = "high"
    elif risk_score >= 0.4:
        risk_level = "medium"
    else:
        risk_level = "low"

    # Đề xuất hành động dựa trên risk level
    recommendations = {
        "high": (
            "Can thiep NGAY: 1) Goi dien cho hoc vien, "
            "2) Lien he mentor de ho tro them, "
            "3) Xem xet giam hoc phi/doi lich neu can."
        ),
        "medium": (
            "Theo doi: 1) Gui email nhac nho, "
            "2) De nghi mentor check-in, "
            "3) Danh gia lai sau 3 ngay."
        ),
        "low": "Tiep tuc theo doi binh thuong. Khong can can thiep dac biet.",
    }

    return {
        "found": True,
        "student_id": student_id,
        "student_name": student["name"],
        "risk_score": risk_score,
        "risk_level": risk_level,
        "signals": signals,
        "recommendation": recommendations[risk_level],
        "formula": "risk = 0.30*inactive + 0.25*attendance + 0.20*grade + 0.25*payment",
    }
