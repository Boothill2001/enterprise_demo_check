"""
In-memory approval store — lưu trữ các yêu cầu phê duyệt.

WHY in-memory? Đơn giản cho demo, không cần setup Redis/PostgreSQL.
Production sẽ dùng Redis (cho speed) hoặc PostgreSQL (cho durability).

PHỎNG VẤN: "HITL là gì? Tại sao cần?"
→ Human-In-The-Loop = AI đề xuất, human quyết định.
  Với các action nhạy cảm (xóa data, thay đổi grade, refund),
  AI KHÔNG ĐƯỢC tự ý thực hiện. Phải có human review + approve.
  Đây là best practice trong Responsible AI.

PHỎNG VẤN: "Tại sao dùng dict thay vì list?"
→ Dict cho O(1) lookup bằng approval_id.
  List phải scan O(n) để tìm. Khi có 10000 approvals, dict nhanh hơn rất nhiều.
"""

from datetime import datetime, timezone
from typing import Optional
import uuid


# ---------------------------------------------------------------------------
# Dict-based store: {approval_id: ApprovalRequest}
# WHY dict? O(1) lookup by approval_id. Production dùng Redis/DB.
# ---------------------------------------------------------------------------
APPROVAL_STORE: dict[str, dict] = {}


def _now_iso() -> str:
    """Trả về ISO timestamp hiện tại (UTC)."""
    return datetime.now(timezone.utc).isoformat()


def add_approval(
    approval_id: str,
    run_id: str,
    query: str,
    user_id: str,
    user_role: str,
    proposed_action: dict,
    risk_level: str,
    reason: str,
    evidence: list[dict],
) -> dict:
    """
    Thêm 1 approval request mới vào store.

    WHY tách store ra module riêng?
    → Single Responsibility Principle. Store chỉ lo CRUD,
      business logic (submit/approve/reject) nằm ở approval.py.
      Dễ swap implementation (in-memory → Redis) mà không sửa logic.
    """
    record = {
        "approval_id": approval_id,
        "run_id": run_id,
        "query": query,
        "user_id": user_id,
        "user_role": user_role,
        "proposed_action": proposed_action,
        "risk_level": risk_level,
        "reason": reason,
        "evidence": evidence,
        "status": "pending",
        "reviewer_id": None,
        "reviewed_at": None,
        "reject_reason": "",
        "created_at": _now_iso(),
    }
    APPROVAL_STORE[approval_id] = record
    return record


def get_approval(approval_id: str) -> Optional[dict]:
    """
    Lấy 1 approval request theo ID.
    Trả về None nếu không tìm thấy.
    """
    return APPROVAL_STORE.get(approval_id)


def update_approval(
    approval_id: str,
    status: str,
    reviewer_id: str = "system",
    reject_reason: str = "",
) -> bool:
    """
    Cập nhật status của approval request.

    IDEMPOTENCY CHECK: nếu đã approved/rejected rồi thì không cho đổi nữa.

    PHỎNG VẤN: "Idempotency là gì? Tại sao quan trọng?"
    → Approve 2 lần = approve 1 lần. Nếu không check idempotency:
      - Network retry → approve 2 lần → action chạy 2 lần → data sai.
      - User click nút 2 lần → cùng vấn đề.
      Idempotency đảm bảo KẾT QUẢ GIỐNG NHAU dù gọi bao nhiêu lần.
    """
    record = APPROVAL_STORE.get(approval_id)
    if record is None:
        return False

    # Idempotency: đã xử lý rồi thì không cho đổi
    if record["status"] in ("approved", "rejected"):
        return False

    record["status"] = status
    record["reviewer_id"] = reviewer_id
    record["reviewed_at"] = _now_iso()
    record["reject_reason"] = reject_reason
    return True


def get_all_pending() -> list[dict]:
    """
    Lấy tất cả approval requests đang chờ (status = "pending").

    WHY filter ở store level?
    → Giảm data truyền giữa các layer. Nếu có 10000 records
      mà chỉ 5 pending, không cần trả về hết 10000.
    """
    return [
        record
        for record in APPROVAL_STORE.values()
        if record["status"] == "pending"
    ]
