"""Tests for resilience patterns: retry, circuit breaker, fallback."""

from app.resilience.circuit_breaker import CircuitBreaker, CircuitState
from app.resilience.fallback import get_fallback_response


class TestCircuitBreaker:
    def test_initial_state_closed(self):
        cb = CircuitBreaker("test", failure_threshold=3, recovery_timeout=10)
        assert cb.state == CircuitState.CLOSED

    def test_opens_after_threshold(self):
        cb = CircuitBreaker("test", failure_threshold=3, recovery_timeout=10)
        for _ in range(3):
            cb.record_failure()
        assert cb.state == CircuitState.OPEN

    def test_blocks_when_open(self):
        cb = CircuitBreaker("test", failure_threshold=2, recovery_timeout=999)
        cb.record_failure()
        cb.record_failure()
        assert cb.can_execute() is False

    def test_success_resets_counter(self):
        cb = CircuitBreaker("test", failure_threshold=3, recovery_timeout=10)
        cb.record_failure()
        cb.record_failure()
        cb.record_success()
        assert cb.state == CircuitState.CLOSED
        assert cb.failure_count == 0


class TestFallback:
    def test_fallback_response_has_status(self):
        resp = get_fallback_response("investigation")
        assert isinstance(resp, dict)
        assert resp["status"] == "fallback"

    def test_fallback_for_unknown_intent(self):
        resp = get_fallback_response("nonexistent_intent")
        assert resp is not None
        assert "final_answer" in resp
