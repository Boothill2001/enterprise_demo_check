"""
Tool Registry — Đăng ký và quản lý TẤT CẢ tools trong hệ thống.

WHY cần registry pattern?
- Agent cần biết có NHỮNG TOOL NÀO để chọn tool phù hợp với câu hỏi.
- Mỗi tool có metadata (risk_level, permission, schema) → agent quyết định
  có cần human approval không TRƯỚC KHI gọi tool.
- OpenAI function-calling format → dễ integrate với bất kỳ LLM nào.

PHỎNG VẤN: "Tại sao dùng decorator pattern?"
→ Developer thêm tool mới chỉ cần thêm @register_tool decorator.
  Không cần sửa registry code. Open-Closed Principle (SOLID).

PHỎNG VẤN: "Tool registry giống gì trong microservices?"
→ Giống Service Registry (Consul, Eureka). Mỗi tool = 1 microservice.
  Registry = danh bạ để agent biết gọi service nào.
"""

import asyncio
import functools
import logging
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Optional

logger = logging.getLogger(__name__)


# ============================================================================
# Tool Definition — Mô tả 1 tool trong hệ thống
# ============================================================================
@dataclass
class ToolDefinition:
    """
    Metadata đầy đủ của 1 tool.

    WHY cần nhiều field?
    - name + description: Cho LLM chọn tool phù hợp
    - risk_level: Quyết định cần approval không
    - required_permission: Kiểm tra trước khi chạy
    - input_schema + output_schema: Validate data vào/ra
    - timeout_seconds + retry_count: Resilience (Phase 2)

    PHỎNG VẤN: "Tại sao risk_level nằm ở tool, không phải ở user?"
    → Vì cùng 1 user, gọi tool read-only thì OK, nhưng gọi tool
      delete thì cần approval. Risk nằm ở ACTION, không phải PERSON.
    """
    name: str
    description: str
    function: Callable
    risk_level: str  # "read_only", "low", "sensitive"
    required_permission: str
    input_schema: dict = field(default_factory=dict)
    output_schema: dict = field(default_factory=dict)
    timeout_seconds: int = 10
    retry_count: int = 2


# ============================================================================
# Registry — Nơi lưu trữ tất cả tools
# ============================================================================
# WHY global dict?
# Decorator @register_tool chạy lúc import module → tự động đăng ký.
# Không cần code nào "gọi" register — chỉ cần import file là đủ.
TOOL_REGISTRY: dict[str, ToolDefinition] = {}


class ToolNotFoundError(Exception):
    """Raised khi agent gọi tool không tồn tại trong registry."""

    def __init__(self, tool_name: str):
        self.tool_name = tool_name
        super().__init__(
            f"Tool '{tool_name}' khong ton tai. "
            f"Cac tool kha dung: {list(TOOL_REGISTRY.keys())}"
        )


class ToolExecutionError(Exception):
    """Raised khi tool chạy bị lỗi (timeout, exception, etc.)."""

    def __init__(self, tool_name: str, reason: str):
        self.tool_name = tool_name
        self.reason = reason
        super().__init__(f"Tool '{tool_name}' loi: {reason}")


# ============================================================================
# Decorator — Cách đăng ký tool đơn giản nhất
# ============================================================================
def register_tool(
    name: str,
    description: str,
    risk_level: str = "read_only",
    required_permission: str = "basic",
    input_schema: Optional[dict] = None,
    output_schema: Optional[dict] = None,
    timeout_seconds: int = 10,
    retry_count: int = 2,
) -> Callable:
    """
    Decorator để đăng ký function thành tool.

    Usage:
        @register_tool(
            name="get_student_profile",
            description="Tra cuu thong tin hoc vien",
            risk_level="read_only",
            required_permission="view_student",
        )
        def get_student_profile(student_id: str) -> dict:
            ...

    WHY decorator thay vì gọi register() thủ công?
    → Khai báo ngay tại function → dễ đọc, dễ maintain.
      Khi xóa function thì tool tự mất khỏi registry.
    """

    def decorator(func: Callable) -> Callable:
        tool_def = ToolDefinition(
            name=name,
            description=description,
            function=func,
            risk_level=risk_level,
            required_permission=required_permission,
            input_schema=input_schema or {},
            output_schema=output_schema or {},
            timeout_seconds=timeout_seconds,
            retry_count=retry_count,
        )
        TOOL_REGISTRY[name] = tool_def

        # Giữ metadata gốc của function (docstring, name, etc.)
        @functools.wraps(func)
        def wrapper(*args: Any, **kwargs: Any) -> Any:
            return func(*args, **kwargs)

        return wrapper

    return decorator


# ============================================================================
# Tool Execution — Gọi tool với error handling
# ============================================================================
def call_tool(tool_name: str, **kwargs: Any) -> dict:
    """
    Gọi tool theo tên, trả về kết quả chuẩn hóa.

    WHY wrap trong dict?
    - Mọi tool trả về cùng format: {"success": bool, "data": ..., "error": ...}
    - Agent xử lý kết quả dễ hơn — không cần biết từng tool trả gì.
    - Logging + metrics dễ hơn khi format thống nhất.

    PHỎNG VẤN: "Nếu tool timeout thì sao?"
    → Retry theo retry_count, nếu vẫn fail thì trả error.
      Circuit breaker (Phase 2) sẽ ngắt nếu tool fail liên tục.
    """
    tool = TOOL_REGISTRY.get(tool_name)
    if not tool:
        raise ToolNotFoundError(tool_name)

    last_error: Optional[Exception] = None

    # Retry loop — thử lại nếu tool fail
    for attempt in range(tool.retry_count + 1):
        try:
            start_time = time.time()
            result = tool.function(**kwargs)
            elapsed_ms = (time.time() - start_time) * 1000

            logger.info(
                "Tool '%s' thanh cong (attempt=%d, latency=%.1fms)",
                tool_name,
                attempt + 1,
                elapsed_ms,
            )

            return {
                "success": True,
                "data": result,
                "tool_name": tool_name,
                "latency_ms": round(elapsed_ms, 1),
                "attempt": attempt + 1,
            }

        except Exception as e:
            last_error = e
            logger.warning(
                "Tool '%s' loi (attempt=%d/%d): %s",
                tool_name,
                attempt + 1,
                tool.retry_count + 1,
                str(e),
            )
            if attempt < tool.retry_count:
                # Backoff trước khi retry
                time.sleep(0.1 * (attempt + 1))

    # Tất cả retries đều fail
    return {
        "success": False,
        "data": None,
        "tool_name": tool_name,
        "error": str(last_error),
        "attempts": tool.retry_count + 1,
    }


# ============================================================================
# Tool Discovery — Cho agent biết có những tools nào
# ============================================================================
def get_tool_definitions() -> list[dict]:
    """
    Trả về danh sách tool definitions theo OpenAI function-calling format.

    WHY format này?
    - Chuẩn industry: OpenAI, Anthropic, Google đều hỗ trợ.
    - LLM dùng descriptions để chọn tool phù hợp.
    - input_schema cho LLM biết cần truyền params gì.

    PHỎNG VẤN: "Làm sao LLM biết dùng tool nào?"
    → LLM đọc description + schema → tự quyết định.
      Giống con người đọc menu để chọn món ăn.
    """
    return [
        {
            "name": tool.name,
            "description": tool.description,
            "parameters": tool.input_schema,
            "risk_level": tool.risk_level,
        }
        for tool in TOOL_REGISTRY.values()
    ]


def get_tools_by_risk_level(risk_level: str) -> list[str]:
    """Lọc tools theo risk level — dùng cho permission checking."""
    return [
        name
        for name, tool in TOOL_REGISTRY.items()
        if tool.risk_level == risk_level
    ]


def get_tool_info(tool_name: str) -> Optional[dict]:
    """Lấy thông tin chi tiết của 1 tool — dùng cho debugging."""
    tool = TOOL_REGISTRY.get(tool_name)
    if not tool:
        return None
    return {
        "name": tool.name,
        "description": tool.description,
        "risk_level": tool.risk_level,
        "required_permission": tool.required_permission,
        "input_schema": tool.input_schema,
        "output_schema": tool.output_schema,
        "timeout_seconds": tool.timeout_seconds,
        "retry_count": tool.retry_count,
    }
