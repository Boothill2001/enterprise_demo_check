"""
Policy Tools — Tra cứu chính sách vận hành.

WHY cần policy search?
- Support/mentor hỏi: "Policy refund thế nào?" → Agent tra cứu trả lời.
- Agent tự tra cứu policy khi cần quyết định (vd: churn intervention).

PHỎNG VẤN: "Keyword search vs Vector search?"
→ Keyword: nhanh, đơn giản, đủ cho vài chục policies.
  Vector (RAG): cần khi có hàng trăm policies, tìm theo ngữ nghĩa.
  Demo dùng keyword vì data nhỏ + transparent cho interviewer.
"""

from app.tools.mock_data import POLICIES
from app.tools.registry import register_tool


@register_tool(
    name="search_operations_policy",
    description=(
        "Tim kiem chinh sach van hanh theo tu khoa. "
        "Vi du: 'churn', 'refund', 'parent', 'escalation'. "
        "Tra ve cac chinh sach co chua tu khoa. "
        "Dung khi can biet quy trinh xu ly mot tinh huong cu the."
    ),
    risk_level="read_only",
    required_permission="view_policy",
    input_schema={
        "type": "object",
        "properties": {
            "keyword": {
                "type": "string",
                "description": "Tu khoa tim kiem, vi du: 'churn', 'refund'",
            }
        },
        "required": ["keyword"],
    },
)
def search_operations_policy(keyword: str) -> dict:
    """
    Tìm kiếm policies theo keyword (case-insensitive).

    WHY trả về tất cả matches thay vì top-1?
    → Nhiều policies có thể liên quan. Agent tự chọn policy phù hợp nhất.
      Giống search engine trả nhiều kết quả.
    """
    keyword_lower = keyword.lower()
    matches: list[dict] = []

    for policy_name, policy_text in POLICIES.items():
        # Tìm trong cả tên policy và nội dung
        if keyword_lower in policy_name.lower() or keyword_lower in policy_text.lower():
            matches.append({
                "policy_name": policy_name,
                "content": policy_text,
            })

    if not matches:
        return {
            "found": False,
            "keyword": keyword,
            "message": f"Khong tim thay chinh sach nao lien quan den '{keyword}'",
            "available_policies": list(POLICIES.keys()),
        }

    return {
        "found": True,
        "keyword": keyword,
        "match_count": len(matches),
        "policies": matches,
    }
