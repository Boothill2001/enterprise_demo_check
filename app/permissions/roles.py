"""
Role Permissions — Định nghĩa quyền truy cập cho từng vai trò.

WHY Role-Based Access Control (RBAC)?
- Mỗi vai trò chỉ được dùng NHỮNG TOOL nhất định.
- Support KHÔNG được gửi tin nhắn phụ huynh (cần manager approve).
- Mentor chỉ thấy học viên ĐƯỢC PHÂN CÔNG cho mình.
- Admin có TOÀN QUYỀN.

PHỎNG VẤN: "RBAC vs ABAC?"
→ RBAC (Role-Based): đơn giản, đủ cho hầu hết ứng dụng.
  ABAC (Attribute-Based): phức tạp hơn, dựa trên attributes
  (time, location, resource properties). Dùng khi RBAC không đủ.

PHỎNG VẤN: "Tại sao denied_tools tách riêng?"
→ Explicit deny > implicit allow.
  Nếu chỉ dùng allowed_tools, khi thêm tool mới phải update
  TẤT CẢ roles. Denied_tools là safety net — tool mới mặc định bị deny
  cho roles nhạy cảm.

PHỎNG VẤN: "Production thì permissions lưu ở đâu?"
→ Database (users table + roles table + permissions table).
  Cache trong Redis để check nhanh. Refresh khi admin thay đổi.
"""

# ============================================================================
# Role Definitions
# ============================================================================
# WHY 4 roles?
# Đủ để demo permission escalation:
# support → không được → escalate lên manager → approve
# Giống thực tế: junior → senior → manager → admin
ROLE_PERMISSIONS: dict[str, dict] = {
    # --- SUPPORT: Nhân viên hỗ trợ ---
    # Có quyền xem data + tạo task + chấm điểm
    # KHÔNG có quyền gửi tin phụ huynh, đổi status
    "support": {
        "allowed_tools": [
            # Read tools — xem thông tin
            "get_student_profile",
            "get_progress_history",
            "get_churn_risk",
            "get_mentor_workload",
            "search_operations_policy",
            "get_support_ticket",
            "get_call_transcript",
            "score_support_quality",
            "get_lead_inquiry_data",
            "score_lead",
            "get_weekly_metrics",
            "get_crm_record",
            # Write tools — tạo task (low risk)
            "create_followup_task",
        ],
        "denied_tools": [
            # Sensitive — cần manager approval
            "send_parent_message",
            "update_student_status",
            "sync_to_crm",
            "generate_ops_report",
        ],
        "can_access_orgs": ["own"],  # Chỉ xem org của mình
        "can_access_students": "all_in_org",  # Tất cả SV trong org
        "can_approve": False,
        "description": "Nhan vien ho tro — xem data, tao task, khong duoc gui tin phu huynh",
    },

    # --- MENTOR: Giảng viên/Cố vấn ---
    # Chỉ xem học viên ĐƯỢC PHÂN CÔNG
    # Có quyền tạo task cho SV của mình
    "mentor": {
        "allowed_tools": [
            "get_student_profile",
            "get_progress_history",
            "get_churn_risk",
            "get_mentor_workload",
            "search_operations_policy",
            "create_followup_task",
        ],
        "denied_tools": [
            "send_parent_message",
            "update_student_status",
            "get_support_ticket",
            "get_call_transcript",
            "score_support_quality",
            "get_lead_inquiry_data",
            "score_lead",
            "sync_to_crm",
            "generate_ops_report",
            "get_weekly_metrics",
        ],
        "can_access_orgs": ["own"],
        "can_access_students": "assigned_only",  # CHỈ SV được phân công
        "can_approve": False,
        "description": "Mentor — chi xem hoc vien duoc phan cong, tao task",
    },

    # --- MANAGER: Quản lý ---
    # Quyền rộng hơn: approve, gửi tin phụ huynh, tạo report
    # Có thể đổi status nhưng vẫn cần confirm
    "manager": {
        "allowed_tools": [
            # Tất cả read tools
            "get_student_profile",
            "get_progress_history",
            "get_churn_risk",
            "get_mentor_workload",
            "search_operations_policy",
            "get_support_ticket",
            "get_call_transcript",
            "score_support_quality",
            "get_lead_inquiry_data",
            "score_lead",
            "get_weekly_metrics",
            "get_crm_record",
            # Write tools
            "create_followup_task",
            "send_parent_message",
            "update_student_status",
            "generate_ops_report",
            "sync_to_crm",
        ],
        "denied_tools": [],  # Manager không bị deny tool nào
        "can_access_orgs": ["own"],  # Vẫn giới hạn theo org
        "can_access_students": "all_in_org",
        "can_approve": True,  # Có quyền approve actions
        "description": "Manager — quyen rong, co the approve actions nhay cam",
    },

    # --- ADMIN: Quản trị hệ thống ---
    # TOÀN QUYỀN — không giới hạn org
    "admin": {
        "allowed_tools": [
            "get_student_profile",
            "get_progress_history",
            "get_churn_risk",
            "get_mentor_workload",
            "search_operations_policy",
            "get_support_ticket",
            "get_call_transcript",
            "score_support_quality",
            "get_lead_inquiry_data",
            "score_lead",
            "get_weekly_metrics",
            "get_crm_record",
            "create_followup_task",
            "send_parent_message",
            "update_student_status",
            "generate_ops_report",
            "sync_to_crm",
        ],
        "denied_tools": [],
        "can_access_orgs": ["all"],  # Truy cập TẤT CẢ orgs
        "can_access_students": "all",  # Tất cả SV
        "can_approve": True,
        "description": "Admin — toan quyen, khong gioi han org",
    },
}

# ============================================================================
# Mock Users — Dữ liệu user để test permissions
# ============================================================================
# WHY cần mock users?
# Permission checker cần biết user thuộc role nào, org nào, mentor nào.
MOCK_USERS: dict[str, dict] = {
    "user_support_01": {
        "user_id": "user_support_01",
        "name": "Nguyen Support",
        "role": "support",
        "org_id": "org_001",
        "mentor_id": None,
    },
    "user_mentor_01": {
        "user_id": "user_mentor_01",
        "name": "Pham Duc",
        "role": "mentor",
        "org_id": "org_001",
        "mentor_id": "MEN001",  # Là mentor MEN001
    },
    "user_mentor_02": {
        "user_id": "user_mentor_02",
        "name": "Vo Linh",
        "role": "mentor",
        "org_id": "org_002",
        "mentor_id": "MEN002",
    },
    "user_manager_01": {
        "user_id": "user_manager_01",
        "name": "Tran Manager",
        "role": "manager",
        "org_id": "org_001",
    },
    "user_admin_01": {
        "user_id": "user_admin_01",
        "name": "Le Admin",
        "role": "admin",
        "org_id": "org_001",
    },
}
