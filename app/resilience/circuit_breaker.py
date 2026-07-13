"""
Circuit Breaker pattern — "Cầu dao tự ngắt" cho external service calls.

Khi 1 service fail liên tục, circuit breaker ngắt kết nối để:
1. Tránh gọi service đang chết → tiết kiệm resource + giảm latency.
2. Cho service thời gian phục hồi (không bị bombardier bởi requests).
3. Trả fallback response ngay cho user (thay vì chờ timeout 30s).

STATE MACHINE:
  ┌─────────┐   fail >= threshold   ┌──────────┐
  │ CLOSED  │ ──────────────────────→│   OPEN   │
  │(bình    │                        │(block all│
  │ thường) │                        │ requests)│
  └─────────┘                        └──────────┘
       ↑                                  │
       │ success                   timeout │
       │                                  ↓
       │                           ┌──────────┐
       └───────────────────────────│HALF_OPEN │
                                   │(thử 1    │
                                   │ request) │
                                   └──────────┘
                                        │
                                   fail │
                                        ↓
                                   ┌──────────┐
                                   │   OPEN   │
                                   └──────────┘

PHỎNG VẤN: "Tại sao cần circuit breaker?"
→ Nếu không có CB, khi service chết → mỗi request vẫn gọi → chờ timeout
  (ví dụ 30s) → user chờ rất lâu → toàn bộ hệ thống chậm (cascading failure).
  Với CB → detect service chết → trả fallback ngay (<10ms) → user không chờ.

PHỎNG VẤN: "Cascading failure là gì?"
→ Service A gọi Service B (đang chết). A chờ 30s timeout → A chậm.
  Service C gọi A → A chậm → C cũng chờ → C chậm.
  Cứ thế lan ra toàn bộ hệ thống. Circuit breaker CẮT chuỗi này.
"""

import time
from enum import Enum
from typing import Optional


class CircuitState(Enum):
    """
    3 trạng thái của circuit breaker.

    CLOSED = bình thường, cho request đi qua, đếm failures.
    OPEN = ngắt, block tất cả requests, trả fallback.
    HALF_OPEN = thử nghiệm, cho 1 request đi qua để test service.
    """
    CLOSED = "closed"
    OPEN = "open"
    HALF_OPEN = "half_open"


class CircuitBreaker:
    """
    Circuit Breaker implementation.

    Parameters:
        name: tên service mà CB bảo vệ (để logging/monitoring)
        failure_threshold: số lần fail liên tiếp trước khi OPEN (default 3)
        recovery_timeout: giây chờ trước khi thử HALF_OPEN (default 30)

    Usage:
        cb = CircuitBreaker("external_api", failure_threshold=3, recovery_timeout=30)

        if cb.can_execute():
            try:
                result = await call_external_api()
                cb.record_success()
            except Exception:
                cb.record_failure()
                result = get_fallback_response()
        else:
            result = get_fallback_response()
    """

    def __init__(
        self,
        name: str,
        failure_threshold: int = 3,
        recovery_timeout: float = 30.0,
    ) -> None:
        self.name = name
        self.failure_threshold = failure_threshold
        self.recovery_timeout = recovery_timeout

        # State
        self.state = CircuitState.CLOSED
        self.failure_count: int = 0
        self.success_count: int = 0
        self.last_failure_time: float = 0.0

        # Metrics — để monitoring dashboard hiển thị
        self.total_calls: int = 0
        self.total_failures: int = 0
        self.total_trips: int = 0  # Số lần chuyển sang OPEN

    def can_execute(self) -> bool:
        """
        Kiểm tra xem có được gọi service không.

        Returns:
            True = cho phép gọi service.
            False = service đang bị ngắt, dùng fallback.

        Logic:
        - CLOSED → luôn cho phép.
        - OPEN → check recovery_timeout:
            - Đã qua timeout → chuyển HALF_OPEN → cho 1 request thử.
            - Chưa qua timeout → block.
        - HALF_OPEN → cho phép (đang thử nghiệm).
        """
        self.total_calls += 1

        if self.state == CircuitState.CLOSED:
            return True

        if self.state == CircuitState.OPEN:
            # Đã chờ đủ lâu chưa?
            elapsed = time.time() - self.last_failure_time
            if elapsed >= self.recovery_timeout:
                # Chuyển sang HALF_OPEN: thử 1 request
                self.state = CircuitState.HALF_OPEN
                return True
            return False

        if self.state == CircuitState.HALF_OPEN:
            return True

        return False

    def record_success(self) -> None:
        """
        Ghi nhận service call thành công.

        HALF_OPEN + success → CLOSED (service đã hồi phục).
        CLOSED + success → reset failure_count.
        """
        if self.state == CircuitState.HALF_OPEN:
            # Service hồi phục → quay lại CLOSED
            self.state = CircuitState.CLOSED
            self.failure_count = 0
            self.success_count = 0

        # Reset failure count khi thành công
        self.failure_count = 0
        self.success_count += 1

    def record_failure(self) -> None:
        """
        Ghi nhận service call thất bại.

        Tăng failure_count. Nếu >= threshold → chuyển OPEN.
        HALF_OPEN + failure → OPEN (service vẫn chưa hồi phục).
        """
        self.failure_count += 1
        self.total_failures += 1
        self.last_failure_time = time.time()

        if self.state == CircuitState.HALF_OPEN:
            # Test request fail → service vẫn chết → quay lại OPEN
            self.state = CircuitState.OPEN
            self.total_trips += 1

        elif self.failure_count >= self.failure_threshold:
            # Fail quá nhiều → ngắt circuit
            self.state = CircuitState.OPEN
            self.total_trips += 1

    def get_state(self) -> dict:
        """
        Trả về state hiện tại. Dùng cho monitoring dashboard.

        Returns:
            dict với name, state, failure_count, total_calls, total_failures, total_trips
        """
        return {
            "name": self.name,
            "state": self.state.value,
            "failure_count": self.failure_count,
            "failure_threshold": self.failure_threshold,
            "recovery_timeout": self.recovery_timeout,
            "total_calls": self.total_calls,
            "total_failures": self.total_failures,
            "total_trips": self.total_trips,
        }

    def reset(self) -> None:
        """Reset circuit breaker về trạng thái ban đầu. Dùng cho testing."""
        self.state = CircuitState.CLOSED
        self.failure_count = 0
        self.success_count = 0
        self.last_failure_time = 0.0
        self.total_calls = 0
        self.total_failures = 0
        self.total_trips = 0


# ---------------------------------------------------------------------------
# Global circuit breakers cho các services khác nhau
#
# WHY global instances?
# → Circuit breaker cần track state ACROSS requests.
#   Nếu mỗi request tạo CB mới → failure count luôn = 0 → không bao giờ trip.
#
# PHỎNG VẤN: "Mỗi service cần CB riêng hay chung 1 CB?"
# → Riêng. Nếu chung: tool A fail → CB trip → tool B cũng bị block (sai).
#   Mỗi tool/service có CB riêng → tool A fail không ảnh hưởng tool B.
# ---------------------------------------------------------------------------

tool_circuit_breaker = CircuitBreaker(
    "tools",
    failure_threshold=3,
    recovery_timeout=30,
)

llm_circuit_breaker = CircuitBreaker(
    "llm",
    failure_threshold=5,  # LLM đắt hơn, threshold cao hơn
    recovery_timeout=60,
)
