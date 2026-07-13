"""
Lead Scoring Tools — Chấm điểm khách hàng tiềm năng.

WHY lead scoring?
- Đội sales có 25 leads nhưng chỉ gọi được 10 cuộc/ngày.
- Agent chấm điểm để ưu tiên: gọi lead 82 điểm trước lead 35 điểm.
- Tương tự ML feature engineering nhưng rule-based → transparent.

PHỎNG VẤN: "Lead scoring giống gì trong ML?"
→ Giống classification/regression:
  - Features: interest_level, budget, response_time, etc.
  - Weights: domain expert thay vì learned
  - Output: score + grade (A/B/C/D)
  Production: dùng ML model trained trên historical conversion data.
"""

from app.tools.mock_data import LEADS
from app.tools.registry import register_tool


@register_tool(
    name="get_lead_inquiry_data",
    description=(
        "Tra cuu thong tin lead (khach hang tiem nang) theo lead_id. "
        "Tra ve: ten, nguon, muc do quan tam, ngan sach, thoi gian phan hoi."
    ),
    risk_level="read_only",
    required_permission="view_lead",
    input_schema={
        "type": "object",
        "properties": {
            "lead_id": {
                "type": "string",
                "description": "Ma lead, vi du: LEAD001",
            }
        },
        "required": ["lead_id"],
    },
)
def get_lead_inquiry_data(lead_id: str) -> dict:
    """Tra cứu thông tin lead."""
    lead = LEADS.get(lead_id)
    if not lead:
        return {
            "found": False,
            "error": f"Khong tim thay lead voi ma '{lead_id}'",
            "suggestion": f"Cac ma lead hop le: {list(LEADS.keys())}",
        }

    return {"found": True, **lead}


@register_tool(
    name="score_lead",
    description=(
        "Cham diem lead dua tren nhieu tieu chi: "
        "muc do quan tam, thoi gian phan hoi, ngan sach, "
        "trinh do hoc van, nguon tim den. "
        "Tra ve: diem so (0-100), xep hang (A/B/C/D), "
        "ly do chi tiet, va de xuat hanh dong."
    ),
    risk_level="read_only",
    required_permission="view_lead",
    input_schema={
        "type": "object",
        "properties": {
            "lead_id": {
                "type": "string",
                "description": "Ma lead, vi du: LEAD001",
            }
        },
        "required": ["lead_id"],
    },
)
def score_lead(lead_id: str) -> dict:
    """
    Chấm điểm lead bằng weighted criteria.

    WHY 5 criteria?
    → Đủ để demo multi-factor scoring mà không quá phức tạp.
      Production có thể thêm: industry, company size, engagement history.

    Weighted formula (tổng = 100 điểm):
    - interest_level: 30% (quan tâm cao = chuyển đổi cao)
    - response_time: 20% (phản hồi nhanh = nghiêm túc)
    - budget: 20% (ngân sách cao = dễ close)
    - previous_education: 15% (trình độ cao = học nhanh, ít churn)
    - source quality: 15% (referral > website > social media > ad)
    """
    lead = LEADS.get(lead_id)
    if not lead:
        return {
            "found": False,
            "error": f"Khong tim thay lead '{lead_id}'",
        }

    reasoning: list[dict] = []

    # --- Criterion 1: Interest Level (weight: 30%) ---
    interest_map = {"high": 90, "medium": 60, "low": 25}
    interest_score = interest_map.get(lead["interest_level"], 50)
    reasoning.append({
        "criterion": "interest_level",
        "value": lead["interest_level"],
        "raw_score": interest_score,
        "weight": 0.30,
        "weighted_score": round(interest_score * 0.30, 1),
        "detail": f"Muc do quan tam: {lead['interest_level']}",
    })

    # --- Criterion 2: Response Time (weight: 20%) ---
    # Nhanh hơn = điểm cao hơn. <= 1h = 100, >= 48h = 10
    response_hours = lead["response_time_hours"]
    if response_hours <= 1:
        response_score = 100
    elif response_hours <= 4:
        response_score = 85
    elif response_hours <= 12:
        response_score = 65
    elif response_hours <= 24:
        response_score = 45
    else:
        response_score = max(10, 100 - response_hours * 2)
    reasoning.append({
        "criterion": "response_time",
        "value": f"{response_hours}h",
        "raw_score": response_score,
        "weight": 0.20,
        "weighted_score": round(response_score * 0.20, 1),
        "detail": f"Thoi gian phan hoi: {response_hours} gio",
    })

    # --- Criterion 3: Budget (weight: 20%) ---
    budget_map = {"high": 90, "medium": 60, "low": 25}
    budget_score = budget_map.get(lead["budget"], 50)
    reasoning.append({
        "criterion": "budget",
        "value": lead["budget"],
        "raw_score": budget_score,
        "weight": 0.20,
        "weighted_score": round(budget_score * 0.20, 1),
        "detail": f"Ngan sach: {lead['budget']}",
    })

    # --- Criterion 4: Previous Education (weight: 15%) ---
    edu_map = {"university": 85, "college": 70, "self_taught": 55, "none": 30}
    edu_score = edu_map.get(lead["previous_education"], 50)
    reasoning.append({
        "criterion": "previous_education",
        "value": lead["previous_education"],
        "raw_score": edu_score,
        "weight": 0.15,
        "weighted_score": round(edu_score * 0.15, 1),
        "detail": f"Trinh do hoc van: {lead['previous_education']}",
    })

    # --- Criterion 5: Source Quality (weight: 15%) ---
    # Referral tốt nhất (tin tưởng cao), ad kém nhất (traffic lạnh)
    source_map = {"referral": 90, "website": 70, "event": 65, "facebook_ad": 35, "google_ad": 40}
    source_score = source_map.get(lead["source"], 50)
    reasoning.append({
        "criterion": "source_quality",
        "value": lead["source"],
        "raw_score": source_score,
        "weight": 0.15,
        "weighted_score": round(source_score * 0.15, 1),
        "detail": f"Nguon: {lead['source']}",
    })

    # --- Tính tổng điểm ---
    total_score = round(sum(r["weighted_score"] for r in reasoning))

    # Xếp hạng: A (>=80), B (>=60), C (>=40), D (<40)
    if total_score >= 80:
        grade = "A"
    elif total_score >= 60:
        grade = "B"
    elif total_score >= 40:
        grade = "C"
    else:
        grade = "D"

    # Đề xuất hành động
    actions = {
        "A": "UU TIEN CAO: Goi dien ngay trong 2 gio. Chuan bi demo khoa hoc.",
        "B": "UU TIEN TRUNG BINH: Goi dien trong 24 gio. Gui tai lieu qua email.",
        "C": "THEO DOI: Gui email nurture. Hen goi lai sau 1 tuan.",
        "D": "THAP: Them vao danh sach email marketing. Khong can goi dien.",
    }

    return {
        "found": True,
        "lead_id": lead_id,
        "lead_name": lead["name"],
        "score": total_score,
        "grade": grade,
        "reasoning": reasoning,
        "recommended_action": actions[grade],
        "formula": (
            "score = 0.30*interest + 0.20*response_time + 0.20*budget "
            "+ 0.15*education + 0.15*source"
        ),
    }
