"""
Metrics collection — thu thập số liệu cho monitoring dashboard.

PHỎNG VẤN: "Monitoring quan trọng như thế nào?"
→ Không có monitoring = lái xe bịt mắt. Bạn không biết:
  - Hệ thống có đang hoạt động bình thường không?
  - Latency tăng bất thường không?
  - Có tool nào đang fail liên tục không?
  - User nào đang bị error nhiều nhất?

WHY in-memory metrics?
→ Demo đơn giản. Production dùng Prometheus (time-series DB)
  + Grafana (dashboard) hoặc Datadog/CloudWatch.

PHỎNG VẤN: "4 golden signals of monitoring là gì?"
→ 1. Latency — request mất bao lâu?
   2. Traffic — bao nhiêu requests/second?
   3. Errors — bao nhiêu % requests fail?
   4. Saturation — resource sắp hết chưa? (CPU, memory, connections)
"""

import statistics
from threading import Lock
from typing import Optional


class MetricsCollector:
    """
    Thu thập metrics cho monitoring dashboard.

    Thread-safe bằng Lock vì metrics có thể được ghi từ nhiều async tasks.

    PHỎNG VẤN: "Tại sao cần thread-safe?"
    → Web server xử lý nhiều requests đồng thời. Nếu 2 requests
      cùng ghi metrics mà không lock → data race → số liệu sai.
      Lock đảm bảo chỉ 1 thread ghi tại 1 thời điểm.
    """

    def __init__(self) -> None:
        self._lock = Lock()
        self.run_latencies: list[float] = []
        self.run_statuses: list[str] = []  # "completed" or "failed"
        self.tool_results: list[dict] = []  # {"tool": str, "success": bool, "latency_ms": float}
        self.approval_results: list[str] = []  # "approved" / "rejected"
        self.circuit_breaker_trips: int = 0
        self.error_counts: dict[str, int] = {}  # {error_type: count}

    def record_run(
        self,
        latency_ms: float,
        status: str,
        error_type: Optional[str] = None,
    ) -> None:
        """
        Ghi lại kết quả 1 agent run.

        Parameters:
            latency_ms: tổng thời gian xử lý
            status: "completed" hoặc "failed"
            error_type: loại lỗi (nếu có), ví dụ "timeout", "permission_denied"
        """
        with self._lock:
            self.run_latencies.append(latency_ms)
            self.run_statuses.append(status)
            if error_type:
                self.error_counts[error_type] = self.error_counts.get(error_type, 0) + 1

    def record_tool_call(
        self,
        tool_name: str,
        success: bool,
        latency_ms: float,
    ) -> None:
        """
        Ghi lại kết quả 1 tool call.

        WHY track per-tool metrics?
        → Phát hiện tool nào hay fail → fix hoặc add fallback.
          Ví dụ: tool "get_progress" fail 30% → cần check API bên ngoài.
        """
        with self._lock:
            self.tool_results.append({
                "tool": tool_name,
                "success": success,
                "latency_ms": latency_ms,
            })

    def record_approval(self, result: str) -> None:
        """Ghi lại kết quả approval: "approved" hoặc "rejected"."""
        with self._lock:
            self.approval_results.append(result)

    def record_circuit_breaker_trip(self) -> None:
        """Ghi lại 1 lần circuit breaker trip (CLOSED → OPEN)."""
        with self._lock:
            self.circuit_breaker_trips += 1

    def get_summary(self) -> dict:
        """
        Tính toán metrics tổng hợp.

        PHỎNG VẤN: "Tại sao dùng p95 thay vì average?"
        → Average bị ảnh hưởng bởi outliers. Nếu 99 requests mất 100ms
          và 1 request mất 10000ms:
          - avg = 199ms (trông ổn)
          - p95 = 100ms (thực tế tốt)
          - p99 = 10000ms (thấy rõ outlier)

        p50 = median latency (50% requests nhanh hơn giá trị này)
        p95 = 95th percentile (chỉ 5% requests chậm hơn giá trị này)

        PHỎNG VẤN: "SLA thường dùng percentile nào?"
        → p99 hoặc p99.9. Ví dụ: "99.9% requests phải trả về trong 500ms".
          Nếu dùng average, 99 requests 100ms + 1 request 60000ms → avg 697ms
          → vi phạm SLA mà average không thấy.
        """
        with self._lock:
            total = len(self.run_statuses)
            if total == 0:
                return {
                    "total_runs": 0,
                    "success_rate": 0.0,
                    "avg_latency_ms": 0.0,
                    "p50_latency_ms": 0.0,
                    "p95_latency_ms": 0.0,
                    "error_rate": 0.0,
                    "approval_rate": 0.0,
                    "tool_success_rate": 0.0,
                    "circuit_breaker_trips": self.circuit_breaker_trips,
                    "error_counts": dict(self.error_counts),
                }

            success_count = self.run_statuses.count("completed")
            latencies_sorted = sorted(self.run_latencies)

            # Tính percentile — dùng index-based approach
            # WHY int(total * 0.5)? Đây là nearest-rank method, đơn giản và phổ biến.
            p50_idx = min(int(total * 0.5), total - 1)
            p95_idx = min(int(total * 0.95), total - 1)

            # Tool success rate
            total_tools = len(self.tool_results)
            tool_success = sum(1 for t in self.tool_results if t["success"])

            # Approval rate
            total_approvals = len(self.approval_results)
            approved_count = self.approval_results.count("approved")

            return {
                "total_runs": total,
                "success_rate": round(success_count / total, 4),
                "avg_latency_ms": round(statistics.mean(self.run_latencies), 2),
                "p50_latency_ms": round(latencies_sorted[p50_idx], 2),
                "p95_latency_ms": round(latencies_sorted[p95_idx], 2),
                "error_rate": round(1 - (success_count / total), 4),
                "approval_rate": round(approved_count / total_approvals, 4) if total_approvals > 0 else 0.0,
                "tool_success_rate": round(tool_success / total_tools, 4) if total_tools > 0 else 0.0,
                "circuit_breaker_trips": self.circuit_breaker_trips,
                "error_counts": dict(self.error_counts),
            }

    def reset(self) -> None:
        """Reset tất cả metrics. Dùng cho testing."""
        with self._lock:
            self.run_latencies.clear()
            self.run_statuses.clear()
            self.tool_results.clear()
            self.approval_results.clear()
            self.circuit_breaker_trips = 0
            self.error_counts.clear()


# ---------------------------------------------------------------------------
# Singleton instance — toàn bộ hệ thống dùng chung 1 collector
#
# WHY singleton? Metrics cần aggregate từ TẤT CẢ requests.
# Nếu mỗi request tạo MetricsCollector riêng → data bị phân tán → vô nghĩa.
# ---------------------------------------------------------------------------
metrics_collector = MetricsCollector()


# ---------------------------------------------------------------------------
# Module-level convenience functions
# ---------------------------------------------------------------------------

def record_run(latency_ms: float, status: str, error_type: Optional[str] = None) -> None:
    """Shortcut: ghi run metrics vào singleton collector."""
    metrics_collector.record_run(latency_ms, status, error_type)


def record_tool_call(tool_name: str, success: bool, latency_ms: float) -> None:
    """Shortcut: ghi tool call metrics."""
    metrics_collector.record_tool_call(tool_name, success, latency_ms)


def record_approval(result: str) -> None:
    """Shortcut: ghi approval result."""
    metrics_collector.record_approval(result)


def get_summary() -> dict:
    """Shortcut: lấy metrics summary từ singleton."""
    return metrics_collector.get_summary()
