"""
Mentor Tools — Công cụ tra cứu thông tin mentor.

WHY cần mentor tools?
- Agent kiểm tra workload trước khi assign thêm học viên.
- Tránh overload mentor → ảnh hưởng chất lượng giảng dạy.

PHỎNG VẤN: "Workload balancing giải quyết vấn đề gì?"
→ Đảm bảo công bằng giữa mentors + chất lượng teaching.
  Giống load balancing trong distributed systems.
"""

from app.tools.mock_data import MENTORS
from app.tools.registry import register_tool


@register_tool(
    name="get_mentor_workload",
    description=(
        "Tra cuu thong tin va muc do workload cua mentor. "
        "Tra ve: ten, so hoc vien hien tai, so hoc vien toi da, "
        "ti le workload (%), va trang thai (available/busy/overloaded). "
        "Dung khi can kiem tra mentor con nhan them hoc vien khong."
    ),
    risk_level="read_only",
    required_permission="view_mentor",
    input_schema={
        "type": "object",
        "properties": {
            "mentor_id": {
                "type": "string",
                "description": "Ma mentor, vi du: MEN001",
            }
        },
        "required": ["mentor_id"],
    },
)
def get_mentor_workload(mentor_id: str) -> dict:
    """
    Tra cứu thông tin mentor + tính workload percentage.

    WHY tính workload %?
    → Agent quyết định có assign thêm student không.
      > 90% = overloaded → đề xuất assign mentor khác.
      70-90% = busy → cảnh báo.
      < 70% = available → OK.
    """
    mentor = MENTORS.get(mentor_id)
    if not mentor:
        return {
            "found": False,
            "error": f"Khong tim thay mentor voi ma '{mentor_id}'",
            "suggestion": f"Cac ma mentor hop le: {list(MENTORS.keys())}",
        }

    current = mentor["current_students"]
    maximum = mentor["max_students"]
    workload_pct = round((current / maximum) * 100, 1) if maximum > 0 else 0
    available_slots = maximum - current

    # Phân loại trạng thái dựa trên workload
    if workload_pct >= 90:
        status = "overloaded"
        note = "Mentor dang QUA TAI. Khong nen assign them hoc vien."
    elif workload_pct >= 70:
        status = "busy"
        note = f"Mentor con {available_slots} cho trong nhung dang kha ban."
    else:
        status = "available"
        note = f"Mentor con {available_slots} cho trong, san sang nhan them."

    return {
        "found": True,
        **mentor,
        "workload_percentage": workload_pct,
        "available_slots": available_slots,
        "status": status,
        "note": note,
    }
