"""
Tools Package — Tất cả tools cho AI Operations Agent.

WHY import tất cả modules ở đây?
- Khi import app.tools, @register_tool decorators chạy tự động.
- Tất cả tools được đăng ký vào TOOL_REGISTRY.
- Code khác chỉ cần: from app.tools.registry import TOOL_REGISTRY, call_tool

PHỎNG VẤN: "Auto-registration pattern?"
→ Python module import triggers decorator → side effect register.
  Giống Django admin.py autodiscover. Đơn giản nhưng effective.
"""

# Import registry trước (các module khác depend vào nó)
from app.tools.registry import TOOL_REGISTRY, call_tool, get_tool_definitions  # noqa: F401

# Import tool modules — triggers @register_tool decorators
from app.tools import student  # noqa: F401
from app.tools import mentor  # noqa: F401
from app.tools import policy  # noqa: F401
from app.tools import actions  # noqa: F401
from app.tools import lead_scoring  # noqa: F401
from app.tools import support_qa  # noqa: F401
from app.tools import reporting  # noqa: F401
from app.tools import crm  # noqa: F401
