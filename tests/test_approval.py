"""Tests for HITL approval system."""

from app.hitl.store import add_approval, get_approval, update_approval, get_all_pending, APPROVAL_STORE


class TestApprovalStore:
    def setup_method(self):
        APPROVAL_STORE.clear()

    def test_add_approval(self):
        add_approval(
            approval_id="appr_001",
            run_id="run_abc",
            query="Send message to parent",
            user_id="user_001",
            user_role="support",
            proposed_action={"action": "send_parent_message"},
            risk_level="high",
            reason="Sensitive action",
            evidence=[{"tool": "get_student_profile"}],
        )
        assert "appr_001" in APPROVAL_STORE

    def test_get_approval(self):
        add_approval(
            approval_id="appr_002",
            run_id="run_abc",
            query="Update status",
            user_id="user_001",
            user_role="admin",
            proposed_action={"action": "update_status"},
            risk_level="high",
            reason="Test",
            evidence=[],
        )
        result = get_approval("appr_002")
        assert result is not None
        assert result["approval_id"] == "appr_002"
        assert result["status"] == "pending"

    def test_get_nonexistent_approval(self):
        result = get_approval("nonexistent")
        assert result is None

    def test_update_approval(self):
        add_approval(
            approval_id="appr_003",
            run_id="run_abc",
            query="Test",
            user_id="user_001",
            user_role="support",
            proposed_action={},
            risk_level="high",
            reason="Test",
            evidence=[],
        )
        success = update_approval("appr_003", "approved")
        assert success is True
        result = get_approval("appr_003")
        assert result["status"] == "approved"

    def test_idempotent_update(self):
        add_approval(
            approval_id="appr_004",
            run_id="run_abc",
            query="Test",
            user_id="user_001",
            user_role="support",
            proposed_action={},
            risk_level="high",
            reason="Test",
            evidence=[],
        )
        update_approval("appr_004", "approved")
        second = update_approval("appr_004", "approved")
        assert second is False

    def test_get_all_pending(self):
        for i, status in [("005", "pending"), ("006", "approved"), ("007", "pending")]:
            add_approval(
                approval_id=f"appr_{i}",
                run_id="run_abc",
                query="Test",
                user_id="user_001",
                user_role="support",
                proposed_action={},
                risk_level="high",
                reason="Test",
                evidence=[],
            )
        if "appr_006" in APPROVAL_STORE:
            update_approval("appr_006", "approved")
        pending = get_all_pending()
        assert len(pending) == 2
