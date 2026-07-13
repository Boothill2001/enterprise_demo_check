"""
Permission Checker — Kiểm tra quyền truy cập trước khi gọi tool.

WHY cần permission checker?
- Agent KHÔNG được tự ý gọi tool nhạy cảm.
- Mỗi request phải qua 3 lớp kiểm tra:
  1) Tool permission: role có được dùng tool này không?
  2) Org scope: user có quyền truy cập org này không?
  3) Student assignment: mentor có được xem SV này không?

PHỎNG VẤN: "Defense in depth là gì?"
→ Nhiều lớp bảo vệ chồng lên nhau. Nếu 1 lớp bị bypass,
  lớp khác vẫn chặn. Giống firewall + WAF + app-level auth.

PHỎNG VẤN: "Tại sao check permission ở application layer?"
→ Database-level permission (row-level security) tốt nhưng khó maintain.
  Application-level linh hoạt hơn, dễ test, dễ log.
  Best practice: CẢ HAI (defense in depth).
"""

import logging
from dataclasses import dataclass
from typing import Optional

from app.tools.mock_data import MENTORS, STUDENTS
from app.permissions.roles import MOCK_USERS, ROLE_PERMISSIONS

logger = logging.getLogger(__name__)


@dataclass
class PermissionResult:
    """
    Kết quả kiểm tra quyền.

    WHY dùng dataclass thay vì bool?
    → Bool chỉ nói "cho phép" hoặc "không cho phép".
      PermissionResult nói THÊM: tại sao không cho phép?
      Agent dùng reason để giải thích cho user.
      Audit log cần lưu reason.
    """
    allowed: bool
    reason: str
    user_role: str = ""
    tool_name: str = ""
    checks_passed: list[str] = None  # Danh sách checks đã pass
    checks_failed: list[str] = None  # Danh sách checks đã fail

    def __post_init__(self):
        if self.checks_passed is None:
            self.checks_passed = []
        if self.checks_failed is None:
            self.checks_failed = []


def check_permission(
    user_role: str,
    user_id: str,
    tool_name: str,
    resource_id: Optional[str] = None,
    org_id: Optional[str] = None,
) -> PermissionResult:
    """
    Kiểm tra quyền truy cập 3 lớp.

    Luồng kiểm tra:
    1. Role tồn tại? → Nếu không → deny
    2. Tool có trong allowed_tools? → Nếu không → deny
    3. Tool có trong denied_tools? → Nếu có → deny (explicit deny wins)
    4. Org scope: user có quyền truy cập org? → Nếu không → deny
    5. Student assignment (cho mentor): SV có được phân công? → Nếu không → deny

    PHỎNG VẤN: "Explicit deny vs implicit deny?"
    → Explicit deny (denied_tools) luôn THẮNG implicit allow.
      Giống AWS IAM: Deny policy override Allow policy.
      An toàn hơn vì tránh permission leak.
    """
    checks_passed: list[str] = []
    checks_failed: list[str] = []

    # --- Check 1: Role tồn tại ---
    role_config = ROLE_PERMISSIONS.get(user_role)
    if not role_config:
        return PermissionResult(
            allowed=False,
            reason=f"Role '{user_role}' khong ton tai trong he thong",
            user_role=user_role,
            tool_name=tool_name,
            checks_failed=["role_exists"],
        )
    checks_passed.append("role_exists")

    # --- Check 2: Tool có trong allowed_tools ---
    if tool_name not in role_config["allowed_tools"]:
        return PermissionResult(
            allowed=False,
            reason=(
                f"Role '{user_role}' KHONG co quyen su dung tool '{tool_name}'. "
                f"Cac tool duoc phep: {role_config['allowed_tools']}"
            ),
            user_role=user_role,
            tool_name=tool_name,
            checks_passed=checks_passed,
            checks_failed=["tool_allowed"],
        )
    checks_passed.append("tool_allowed")

    # --- Check 3: Tool không trong denied_tools (explicit deny wins) ---
    if tool_name in role_config.get("denied_tools", []):
        return PermissionResult(
            allowed=False,
            reason=(
                f"Tool '{tool_name}' bi DENY TUYET DOI cho role '{user_role}'. "
                f"Can lien he manager hoac admin."
            ),
            user_role=user_role,
            tool_name=tool_name,
            checks_passed=checks_passed,
            checks_failed=["tool_not_denied"],
        )
    checks_passed.append("tool_not_denied")

    # --- Check 4: Org scope ---
    if org_id:
        org_check = _check_org_access(user_role, user_id, org_id)
        if not org_check["allowed"]:
            return PermissionResult(
                allowed=False,
                reason=org_check["reason"],
                user_role=user_role,
                tool_name=tool_name,
                checks_passed=checks_passed,
                checks_failed=["org_scope"],
            )
        checks_passed.append("org_scope")

    # --- Check 5: Student assignment (cho mentor) ---
    if resource_id and resource_id.startswith("STU"):
        student_check = _check_student_access(user_role, user_id, resource_id)
        if not student_check["allowed"]:
            return PermissionResult(
                allowed=False,
                reason=student_check["reason"],
                user_role=user_role,
                tool_name=tool_name,
                checks_passed=checks_passed,
                checks_failed=["student_assignment"],
            )
        checks_passed.append("student_assignment")

    # --- Tất cả checks passed ---
    logger.info(
        "Permission GRANTED: user=%s, role=%s, tool=%s",
        user_id, user_role, tool_name,
    )
    return PermissionResult(
        allowed=True,
        reason=f"Tat ca {len(checks_passed)} kiem tra deu PASS",
        user_role=user_role,
        tool_name=tool_name,
        checks_passed=checks_passed,
    )


def _check_org_access(user_role: str, user_id: str, org_id: str) -> dict:
    """
    Kiểm tra user có quyền truy cập organization này không.

    WHY cần org scope?
    → Multi-tenant: nhiều trung tâm dùng chung platform.
      Trung tâm A KHÔNG được xem data trung tâm B.
    """
    role_config = ROLE_PERMISSIONS[user_role]
    allowed_orgs = role_config.get("can_access_orgs", ["own"])

    # Admin truy cập tất cả
    if "all" in allowed_orgs:
        return {"allowed": True, "reason": "Admin co quyen truy cap tat ca orgs"}

    # Các role khác chỉ truy cập org của mình
    user = MOCK_USERS.get(user_id)
    if user and user.get("org_id") == org_id:
        return {"allowed": True, "reason": f"User thuoc org '{org_id}'"}

    return {
        "allowed": False,
        "reason": (
            f"User '{user_id}' (org: {user.get('org_id') if user else 'unknown'}) "
            f"KHONG co quyen truy cap org '{org_id}'"
        ),
    }


def _check_student_access(
    user_role: str, user_id: str, student_id: str
) -> dict:
    """
    Kiểm tra mentor có quyền xem student này không.

    WHY chỉ check cho mentor?
    → Mentor chỉ xem SV được phân công (privacy).
      Support/manager xem tất cả SV trong org.
      Admin xem tất cả.

    PHỎNG VẤN: "Student privacy trong EdTech?"
    → FERPA (Mỹ), GDPR (EU), PDPA (VN sắp có).
      Chỉ người có thẩm quyền mới xem data SV.
    """
    role_config = ROLE_PERMISSIONS.get(user_role, {})
    access_level = role_config.get("can_access_students", "all_in_org")

    # Không phải assigned_only → cho phép (check org đã xong ở trên)
    if access_level != "assigned_only":
        return {"allowed": True, "reason": f"Role '{user_role}' xem duoc tat ca SV trong org"}

    # Mentor: chỉ xem SV được phân công
    user = MOCK_USERS.get(user_id)
    if not user or not user.get("mentor_id"):
        return {
            "allowed": False,
            "reason": f"User '{user_id}' khong phai mentor",
        }

    mentor_id = user["mentor_id"]
    mentor = MENTORS.get(mentor_id)
    if not mentor:
        return {
            "allowed": False,
            "reason": f"Mentor '{mentor_id}' khong ton tai",
        }

    if student_id in mentor.get("assigned_students", []):
        return {
            "allowed": True,
            "reason": f"Hoc vien '{student_id}' duoc phan cong cho mentor '{mentor_id}'",
        }

    return {
        "allowed": False,
        "reason": (
            f"Hoc vien '{student_id}' KHONG duoc phan cong cho mentor '{mentor_id}'. "
            f"Mentor chi xem duoc: {mentor.get('assigned_students', [])}"
        ),
    }


def get_user_permissions_summary(user_id: str) -> dict:
    """
    Tóm tắt quyền của user — dùng cho debugging và onboarding.

    WHY cần summary?
    → User mới hỏi "Em được dùng tool nào?" → Agent trả lời ngay.
      Không cần gọi check_permission cho từng tool.
    """
    user = MOCK_USERS.get(user_id)
    if not user:
        return {
            "found": False,
            "error": f"Khong tim thay user '{user_id}'",
        }

    role = user["role"]
    role_config = ROLE_PERMISSIONS.get(role, {})

    return {
        "found": True,
        "user_id": user_id,
        "name": user["name"],
        "role": role,
        "org_id": user.get("org_id"),
        "allowed_tools": role_config.get("allowed_tools", []),
        "denied_tools": role_config.get("denied_tools", []),
        "can_approve": role_config.get("can_approve", False),
        "student_access": role_config.get("can_access_students", "none"),
        "org_access": role_config.get("can_access_orgs", []),
        "description": role_config.get("description", ""),
    }
