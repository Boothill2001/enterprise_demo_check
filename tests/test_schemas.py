"""Tests for Pydantic request/response schemas."""

import pytest
from pydantic import ValidationError

from app.schemas.request import AgentRequest, UserRole, FailureSimulation
from app.schemas.response import AgentResponse, StepEvent


class TestAgentRequest:
    def test_valid_request(self):
        req = AgentRequest(query="Check student progress", user_role=UserRole.SUPPORT)
        assert req.query == "Check student progress"
        assert req.user_role == UserRole.SUPPORT

    def test_query_min_length(self):
        with pytest.raises(ValidationError):
            AgentRequest(query="Hi", user_role=UserRole.SUPPORT)

    def test_default_values(self):
        req = AgentRequest(query="Check student progress", user_role=UserRole.SUPPORT)
        assert req.user_id == "user_001"
        assert req.simulate_failure == FailureSimulation.NONE

    def test_all_roles(self):
        for role in UserRole:
            req = AgentRequest(query="Valid query here", user_role=role)
            assert req.user_role == role

    def test_failure_simulation_enum(self):
        req = AgentRequest(
            query="Check student progress",
            user_role=UserRole.SUPPORT,
            simulate_failure=FailureSimulation.TOOL_TIMEOUT,
        )
        assert req.simulate_failure == FailureSimulation.TOOL_TIMEOUT


class TestAgentResponse:
    def test_minimal_response(self):
        resp = AgentResponse(
            run_id="run_abc",
            trace_id="trace_xyz",
            status="completed",
            final_answer="Done",
        )
        assert resp.run_id == "run_abc"
        assert resp.status == "completed"

    def test_response_with_events(self):
        event = StepEvent(
            step_id="check_permission",
            step_name="Permission Check",
            status="completed",
            input={"role": "admin"},
            output={"allowed": True},
            latency_ms=1.5,
        )
        resp = AgentResponse(
            run_id="run_1",
            trace_id="trace_1",
            status="completed",
            final_answer="OK",
            events=[event],
        )
        assert len(resp.events) == 1
        assert resp.events[0].step_id == "check_permission"
