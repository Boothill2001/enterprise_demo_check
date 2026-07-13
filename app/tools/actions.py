"""
Action Tools — Công cụ THỰC HIỆN hành động (write operations).

WHY tách actions ra khỏi read tools?
- Read tools: an toàn, không cần approval.
- Action tools: THAY ĐỔI data → có thể cần human approval.
- Phân tách rõ ràng giúp permission system dễ quản lý.

PHỎNG VẤN: "Read vs Write separation giống pattern nào?"
→ CQRS (Command Query Responsibility Segregation).
  Query = read tools, Command = action tools.
  Trong microservices, read/write có thể scale riêng.

PHỎNG VẤN: "Tại sao send_parent_message cần approval?"
→ Vì gửi tin nhắn cho phụ huynh = hành động nhạy cảm:
  - Sai nội dung → mất uy tín với phụ huynh
  - Học viên dưới 18 tuổi → luật bảo vệ trẻ em
  - Không thể "undo" tin nhắn đã gửi
"""

from datetime import datetime

from app.tools.mock_data import FOLLOWUP_TASKS, STUDENTS, get_next_task_id
from app.tools.registry import register_tool


@register_tool(
    name="create_followup_task",
    description=(
        "Tao task theo doi hoc vien. Vi du: goi dien nhac nho, "
        "hen lich gap mentor, gui tai lieu bo sung. "
        "Task se duoc assign cho nguoi phu trach tuong ung."
    ),
    risk_level="low",
    required_permission="create_task",
    input_schema={
        "type": "object",
        "properties": {
            "student_id": {
                "type": "string",
                "description": "Ma hoc vien can theo doi",
            },
            "task_type": {
                "type": "string",
                "enum": ["call", "email", "meeting", "review", "escalation"],
                "description": "Loai task: goi dien, gui email, hen gap, review, escalate",
            },
            "description": {
                "type": "string",
                "description": "Mo ta chi tiet task can lam",
            },
        },
        "required": ["student_id", "task_type", "description"],
    },
)
def create_followup_task(
    student_id: str, task_type: str, description: str
) -> dict:
    """
    Tạo task follow-up cho học viên.

    WHY risk_level = "low" thay vì "read_only"?
    → Tạo task = tạo data mới, nhưng không ảnh hưởng trực tiếp
      đến học viên. Mentor/support tự quyết định có thực hiện không.
    """
    student = STUDENTS.get(student_id)
    if not student:
        return {
            "success": False,
            "error": f"Khong tim thay hoc vien '{student_id}'",
        }

    valid_types = ["call", "email", "meeting", "review", "escalation"]
    if task_type not in valid_types:
        return {
            "success": False,
            "error": f"Loai task '{task_type}' khong hop le. Chon: {valid_types}",
        }

    task = {
        "task_id": get_next_task_id(),
        "student_id": student_id,
        "student_name": student["name"],
        "task_type": task_type,
        "description": description,
        "assigned_to": student.get("mentor_id", "unassigned"),
        "status": "pending",
        "created_at": datetime.now().isoformat(),
        "due_date": None,  # Production: tính từ SLA
    }

    # Lưu vào mock storage
    FOLLOWUP_TASKS.append(task)

    return {
        "success": True,
        "task": task,
        "message": f"Da tao task '{task_type}' cho hoc vien {student['name']}",
    }


@register_tool(
    name="send_parent_message",
    description=(
        "Gui tin nhan cho phu huynh cua hoc vien. "
        "DAY LA HANH DONG NHAY CAM — can manager approval "
        "cho hoc vien duoi 18 tuoi (theo policy parent_communication). "
        "Tin nhan se duoc gui qua email."
    ),
    risk_level="sensitive",
    required_permission="contact_parent",
    input_schema={
        "type": "object",
        "properties": {
            "student_id": {
                "type": "string",
                "description": "Ma hoc vien",
            },
            "message": {
                "type": "string",
                "description": "Noi dung tin nhan gui phu huynh",
            },
        },
        "required": ["student_id", "message"],
    },
)
def send_parent_message(student_id: str, message: str) -> dict:
    """
    Gửi tin nhắn cho phụ huynh (MOCK — không gửi thật).

    WHY risk_level = "sensitive"?
    → Tin nhắn gửi phụ huynh không thể undo.
      Sai nội dung = mất uy tín với phụ huynh.
      Cần manager review TRƯỚC khi gửi.

    PHỎNG VẤN: "Làm sao đảm bảo agent không tự ý gửi?"
    → Permission system chặn ở 2 lớp:
      1) Role check: support không có quyền "contact_parent"
      2) HITL (Human-In-The-Loop): sensitive actions luôn cần approval
    """
    student = STUDENTS.get(student_id)
    if not student:
        return {
            "success": False,
            "error": f"Khong tim thay hoc vien '{student_id}'",
        }

    if not message.strip():
        return {
            "success": False,
            "error": "Noi dung tin nhan khong duoc de trong",
        }

    # Kiểm tra tuổi — dưới 18 cần approval (flag cho HITL)
    requires_approval = student.get("age", 18) < 18

    return {
        "success": True,
        "mock": True,  # Production: gửi email thật
        "student_id": student_id,
        "student_name": student["name"],
        "parent_email": student.get("parent_email", "unknown"),
        "message_preview": message[:100] + ("..." if len(message) > 100 else ""),
        "requires_manager_approval": requires_approval,
        "reason_for_approval": (
            f"Hoc vien {student['name']} duoi 18 tuoi ({student.get('age')} tuoi). "
            "Theo policy, tin nhan phu huynh can manager phe duyet."
        ) if requires_approval else None,
        "note": "[MOCK] Tin nhan KHONG duoc gui that. Day la demo.",
    }


@register_tool(
    name="update_student_status",
    description=(
        "Cap nhat trang thai hoc vien (active, paused, churned, graduated). "
        "DAY LA HANH DONG NHAY CAM — thay doi trang thai anh huong den "
        "quyen truy cap va bao cao cua hoc vien."
    ),
    risk_level="sensitive",
    required_permission="modify_student",
    input_schema={
        "type": "object",
        "properties": {
            "student_id": {
                "type": "string",
                "description": "Ma hoc vien",
            },
            "new_status": {
                "type": "string",
                "enum": ["active", "paused", "churned", "graduated"],
                "description": "Trang thai moi",
            },
        },
        "required": ["student_id", "new_status"],
    },
)
def update_student_status(student_id: str, new_status: str) -> dict:
    """
    Cập nhật trạng thái học viên (MOCK).

    WHY sensitive?
    → Đổi status = ảnh hưởng trực tiếp:
      - "churned" → mất quyền truy cập khóa học
      - "paused" → tạm dừng billing
      - Không thể undo dễ dàng (cần process để re-activate)
    """
    student = STUDENTS.get(student_id)
    if not student:
        return {
            "success": False,
            "error": f"Khong tim thay hoc vien '{student_id}'",
        }

    valid_statuses = ["active", "paused", "churned", "graduated"]
    if new_status not in valid_statuses:
        return {
            "success": False,
            "error": f"Trang thai '{new_status}' khong hop le. Chon: {valid_statuses}",
        }

    old_status = student["status"]
    if old_status == new_status:
        return {
            "success": False,
            "error": f"Hoc vien da o trang thai '{new_status}' roi",
        }

    # Mock update — không thay đổi data thật trong demo
    return {
        "success": True,
        "mock": True,
        "student_id": student_id,
        "student_name": student["name"],
        "old_status": old_status,
        "new_status": new_status,
        "updated_at": datetime.now().isoformat(),
        "note": "[MOCK] Trang thai KHONG duoc cap nhat that. Day la demo.",
        "side_effects": _get_status_side_effects(new_status),
    }


def _get_status_side_effects(new_status: str) -> list[str]:
    """Liệt kê tác động phụ khi đổi status — giúp agent giải thích cho user."""
    effects = {
        "active": ["Khoi phuc quyen truy cap khoa hoc", "Tiep tuc billing"],
        "paused": ["Tam dung quyen truy cap", "Tam dung billing", "Thong bao mentor"],
        "churned": [
            "Khoa tai khoan",
            "Dung billing",
            "Thong bao mentor",
            "Cap nhat bao cao churn",
        ],
        "graduated": [
            "Danh dau hoan thanh khoa hoc",
            "Gui chung chi",
            "Chuyen sang alumni program",
        ],
    }
    return effects.get(new_status, [])
