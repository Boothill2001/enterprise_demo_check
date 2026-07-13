"""
High-level approval functions — business logic cho HITL flow.

WHY tách approval.py và store.py?
→ store.py = data access layer (CRUD thuần).
  approval.py = business logic layer (tạo ID, fire webhook, validate).
  Khi đổi storage (in-memory → Redis), chỉ sửa store.py, approval.py giữ nguyên.

PHỎNG VẤN: "HITL workflow hoạt động thế nào?"
→ 1. Agent phân tích query → phát hiện action nhạy cảm (risk_level = "high")
   2. Agent KHÔNG thực hiện action → tạo approval request
   3. Human reviewer xem proposed_action + evidence
   4. Human approve/reject
   5. Nếu approve → agent thực hiện action
   6. Webhook notification ở mỗi bước → external systems biết ngay

PHỎNG VẤN: "Những action nào cần HITL?"
→ Bất kỳ action nào KHÔNG THỂ UNDO hoặc ảnh hưởng nhiều người:
  - Xóa data, thay đổi grade, refund tiền
  - Gửi email hàng loạt, thay đổi policy
  - Escalate case lên manager
"""

import uuid
from typing import Optional

from app.hitl.store import (
    add_approval,
    get_all_pending,
    get_approval,
    update_approval,
)


# ---------------------------------------------------------------------------
# Webhook sender — lazy import để tránh circular dependency
# ---------------------------------------------------------------------------

async def _fire_webhook(event_type: str, payload: dict) -> None:
    """
    Gửi webhook notification. Import lazy để tránh circular import.

    WHY fire-and-forget?
    → Webhook fail KHÔNG được block approval flow.
      Approval là critical path, webhook là notification (nice-to-have).
    """
    try:
        from app.webhooks.sender import send_webhook
        from app.config import settings
        await send_webhook(
            url=settings.webhook_url,
            event_type=event_type,
            payload=payload,
        )
    except Exception:
        # Webhook failure must not break approval flow
        pass


async def submit_for_approval(
    run_id: str,
    query: str,
    user_id: str,
    user_role: str,
    proposed_action: dict,
    risk_level: str,
    evidence: list[dict],
    reason: str = "",
) -> str:
    """
    Tạo approval request mới.

    Returns: approval_id (UUID) để frontend dùng polling/webhook track status.

    WHY UUID thay vì auto-increment?
    → UUID không đoán được (secure), không cần centralized counter,
      hoạt động tốt trong distributed system.
    """
    approval_id = f"approval_{uuid.uuid4().hex[:12]}"

    # Nếu không có reason, tự generate từ risk_level
    if not reason:
        reason = f"Action có risk_level={risk_level}, cần human review trước khi thực hiện."

    add_approval(
        approval_id=approval_id,
        run_id=run_id,
        query=query,
        user_id=user_id,
        user_role=user_role,
        proposed_action=proposed_action,
        risk_level=risk_level,
        reason=reason,
        evidence=evidence,
    )

    # Fire webhook notification — external systems biết có approval mới
    await _fire_webhook("approval.created", {
        "approval_id": approval_id,
        "run_id": run_id,
        "risk_level": risk_level,
        "proposed_action": proposed_action,
    })

    return approval_id


async def approve(approval_id: str, reviewer_id: str = "system") -> bool:
    """
    Approve 1 approval request.

    IDEMPOTENCY: approve 2 lần = approve 1 lần.
    Lần đầu → update status → return True.
    Lần 2+ → status đã là "approved" → store.update_approval trả False → return False.
    Cả 2 lần ĐỀU KHÔNG gây side effect bất thường.

    PHỎNG VẤN: "Network retry gây duplicate approve thì sao?"
    → Idempotency guarantee: kết quả giống nhau dù gọi 1 hay 100 lần.
    """
    record = get_approval(approval_id)
    if record is None:
        return False

    # Check idempotency: nếu đã approved rồi, coi như success (nhưng không fire webhook lại)
    if record["status"] == "approved":
        return False

    success = update_approval(
        approval_id=approval_id,
        status="approved",
        reviewer_id=reviewer_id,
    )

    if success:
        await _fire_webhook("approval.approved", {
            "approval_id": approval_id,
            "run_id": record["run_id"],
            "reviewer_id": reviewer_id,
        })

    return success


async def reject(
    approval_id: str,
    reason: str = "",
    reviewer_id: str = "system",
) -> bool:
    """
    Reject 1 approval request.

    Tương tự approve(), có idempotency check.
    reason: lý do reject, để user biết tại sao bị từ chối.
    """
    record = get_approval(approval_id)
    if record is None:
        return False

    if record["status"] == "rejected":
        return False

    success = update_approval(
        approval_id=approval_id,
        status="rejected",
        reviewer_id=reviewer_id,
        reject_reason=reason,
    )

    if success:
        await _fire_webhook("approval.rejected", {
            "approval_id": approval_id,
            "run_id": record["run_id"],
            "reviewer_id": reviewer_id,
            "reason": reason,
        })

    return success


def get_pending() -> list[dict]:
    """
    Lấy danh sách tất cả approval requests đang chờ xử lý.

    Returns: list[dict] compatible với ApprovalItem schema.
    Frontend dùng endpoint này để hiển thị queue cho reviewer.
    """
    return get_all_pending()
