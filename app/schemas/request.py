"""
Request schemas — validate mọi data đi VÀO hệ thống.

WHY Pydantic validation?
- Nếu user gửi student_id = "" (rỗng) mà không validate → agent gọi tool
  với empty string → tool trả về lỗi khó debug → mất thời gian tìm bug.
- Với Pydantic, lỗi bị BẮT NGAY tại cửa vào, trả về message rõ ràng.

PHỎNG VẤN: "Tại sao validate ở API layer thay vì để agent tự xử lý?"
→ Fail fast principle. Validate sớm = lỗi rõ ràng + tiết kiệm compute.
"""

from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class UserRole(str, Enum):
    """4 roles trong hệ thống, mỗi role có quyền khác nhau."""
    SUPPORT = "support"
    MENTOR = "mentor"
    MANAGER = "manager"
    ADMIN = "admin"


class FailureSimulation(str, Enum):
    """Giả lập lỗi để test error handling. Dùng khi demo."""
    NONE = "none"
    TOOL_TIMEOUT = "tool_timeout"
    PERMISSION_DENIED = "permission_denied"
    INVALID_STUDENT = "invalid_student"
    CIRCUIT_BREAKER = "circuit_breaker"
    MALFORMED_ARGS = "malformed_args"


class AgentRequest(BaseModel):
    """
    Request gửi đến agent. Mỗi field có validation rule.

    Ví dụ request:
    {
        "query": "Kiểm tra tại sao student Nguyen An không có update 7 ngày",
        "user_role": "support",
        "user_id": "user_001",
        "org_id": "org_001",
        "student_id": "STU001",
        "simulate_failure": "none"
    }
    """
    query: str = Field(
        ...,
        min_length=5,
        max_length=1000,
        description="Câu hỏi hoặc yêu cầu của user",
        examples=["Kiểm tra tại sao student Nguyen An không có update 7 ngày"],
    )
    user_role: UserRole = Field(
        ...,
        description="Role của user gửi request",
    )
    user_id: str = Field(
        default="user_001",
        description="ID của user gửi request",
    )
    org_id: str = Field(
        default="org_001",
        description="ID tổ chức của user",
    )
    student_id: Optional[str] = Field(
        default=None,
        description="ID học viên (nếu query liên quan đến 1 student cụ thể)",
    )
    simulate_failure: FailureSimulation = Field(
        default=FailureSimulation.NONE,
        description="Giả lập lỗi để demo error handling",
    )
