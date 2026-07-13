"""Tests for permission checking system."""

from app.permissions.checker import check_permission
from app.permissions.roles import ROLE_PERMISSIONS, MOCK_USERS
from app.agent.nodes.check_permission import ROLE_PERMISSIONS as NODE_ROLE_PERMISSIONS


class TestRolePermissions:
    def test_admin_has_all_intents(self):
        expected = {"investigation", "lead_scoring", "support_qa", "report_generation", "action"}
        assert NODE_ROLE_PERMISSIONS["admin"] == expected

    def test_support_has_all_intents(self):
        expected = {"investigation", "support_qa", "lead_scoring", "report_generation", "action"}
        assert NODE_ROLE_PERMISSIONS["support"] == expected

    def test_mentor_limited_intents(self):
        assert "action" not in NODE_ROLE_PERMISSIONS["mentor"]
        assert "lead_scoring" not in NODE_ROLE_PERMISSIONS["mentor"]

    def test_unknown_role_denied(self):
        assert "unknown_role" not in ROLE_PERMISSIONS


class TestCheckPermission:
    def test_admin_allowed_all_tools(self):
        result = check_permission("admin", "user_admin", "get_student_profile")
        assert result.allowed is True

    def test_support_allowed_read_tools(self):
        result = check_permission("support", "user_support", "get_student_profile")
        assert result.allowed is True

    def test_support_denied_sensitive_tool(self):
        result = check_permission("support", "user_support", "update_student_status")
        assert result.allowed is False

    def test_unknown_role_denied(self):
        result = check_permission("hacker", "user_hacker", "get_student_profile")
        assert result.allowed is False


class TestMockUsers:
    def test_mock_users_exist(self):
        assert len(MOCK_USERS) > 0

    def test_mock_user_has_required_fields(self):
        for user in MOCK_USERS.values():
            assert "role" in user
            assert "org_id" in user
