"""Tests for tool registry and mock tools."""

from app.tools.registry import TOOL_REGISTRY, call_tool, get_tool_definitions


class TestToolRegistry:
    def test_tools_registered(self):
        assert len(TOOL_REGISTRY) > 0

    def test_expected_tools_exist(self):
        expected = [
            "get_student_profile",
            "get_progress_history",
            "get_churn_risk",
            "get_mentor_workload",
            "score_lead",
            "get_support_ticket",
            "score_support_quality",
            "generate_ops_report",
            "sync_to_crm",
        ]
        for tool_name in expected:
            assert tool_name in TOOL_REGISTRY, f"Missing tool: {tool_name}"

    def test_tool_definitions_format(self):
        defs = get_tool_definitions()
        assert isinstance(defs, list)
        assert len(defs) > 0
        for d in defs:
            assert "name" in d
            assert "description" in d


class TestStudentTools:
    def test_get_student_profile(self):
        result = call_tool("get_student_profile", student_id="STU001")
        assert result["success"] is True
        assert result["data"]["found"] is True
        assert "name" in result["data"]

    def test_get_student_profile_not_found(self):
        result = call_tool("get_student_profile", student_id="NONEXISTENT")
        assert result["data"]["found"] is False

    def test_get_churn_risk(self):
        result = call_tool("get_churn_risk", student_id="STU001")
        assert result["success"] is True
        assert "risk_score" in result["data"]
        assert 0 <= result["data"]["risk_score"] <= 1


class TestLeadScoring:
    def test_score_lead(self):
        result = call_tool("score_lead", lead_id="LEAD001")
        assert result["success"] is True
        assert "score" in result["data"]
        assert 0 <= result["data"]["score"] <= 100


class TestSupportQA:
    def test_get_support_ticket(self):
        result = call_tool("get_support_ticket", ticket_id="T001")
        assert isinstance(result, dict)

    def test_score_support_quality(self):
        result = call_tool("score_support_quality", ticket_id="T001")
        assert isinstance(result, dict)


class TestReporting:
    def test_generate_ops_report(self):
        result = call_tool("generate_ops_report")
        assert isinstance(result, dict)


class TestCRM:
    def test_sync_to_crm(self):
        result = call_tool("sync_to_crm", student_id="STU001", data={"status": "active"})
        assert isinstance(result, dict)
