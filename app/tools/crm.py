"""
CRM Tools — Tích hợp với hệ thống CRM bên ngoài.

WHY cần CRM integration?
- EdTech thường dùng CRM riêng (Salesforce, HubSpot, Zoho).
- Agent cần sync data giữa internal platform và CRM.
- Đảm bảo sales team có thông tin mới nhất.

PHỎNG VẤN: "Sync CRM real-time hay batch?"
→ Real-time: dùng webhook/API khi data thay đổi (dùng ở đây).
  Batch: chạy cron job sync mỗi giờ/ngày (cho data lớn).
  Hybrid: real-time cho critical data, batch cho analytics.

PHỎNG VẤN: "Nếu CRM API down thì sao?"
→ Circuit breaker (Phase 2) ngắt sau 3 lần fail.
  Queue lại request, retry khi CRM khôi phục.
  Idempotency key đảm bảo không sync duplicate.
"""

from datetime import datetime

from app.tools.mock_data import CRM_RECORDS
from app.tools.registry import register_tool


@register_tool(
    name="sync_to_crm",
    description=(
        "Dong bo du lieu tu he thong noi bo sang CRM. "
        "Ho tro entity types: student, lead. "
        "Tra ve trang thai dong bo (thanh cong/that bai)."
    ),
    risk_level="low",
    required_permission="sync_crm",
    input_schema={
        "type": "object",
        "properties": {
            "entity_type": {
                "type": "string",
                "enum": ["student", "lead"],
                "description": "Loai du lieu can sync: student hoac lead",
            },
            "entity_id": {
                "type": "string",
                "description": "Ma cua entity, vi du: STU001 hoac LEAD001",
            },
            "data": {
                "type": "object",
                "description": "Du lieu can sync sang CRM",
            },
        },
        "required": ["entity_type", "entity_id", "data"],
    },
)
def sync_to_crm(entity_type: str, entity_id: str, data: dict) -> dict:
    """
    Mock sync data sang CRM.

    WHY mock?
    → Demo không có CRM thật. Logic giống production:
      1) Validate entity
      2) Transform data sang CRM format
      3) Call CRM API (mock)
      4) Log kết quả

    PHỎNG VẤN: "Data transformation cần không?"
    → Cần! Internal format khác CRM format.
      Ví dụ: internal dùng "STU001", CRM dùng "CRM-S-001".
      Dùng adapter pattern để transform.
    """
    valid_types = ["student", "lead"]
    if entity_type not in valid_types:
        return {
            "success": False,
            "error": f"Entity type '{entity_type}' khong hop le. Chon: {valid_types}",
        }

    # Check entity tồn tại trong CRM records
    existing_record = CRM_RECORDS.get(entity_type, {}).get(entity_id)

    sync_time = datetime.now().isoformat()

    if existing_record:
        # Update existing record
        return {
            "success": True,
            "mock": True,
            "action": "updated",
            "entity_type": entity_type,
            "entity_id": entity_id,
            "crm_id": existing_record["crm_id"],
            "synced_at": sync_time,
            "data_synced": data,
            "note": "[MOCK] Du lieu KHONG duoc sync that sang CRM.",
        }
    else:
        # Create new record
        new_crm_id = f"CRM-{entity_type[0].upper()}-{entity_id[-3:]}"
        return {
            "success": True,
            "mock": True,
            "action": "created",
            "entity_type": entity_type,
            "entity_id": entity_id,
            "crm_id": new_crm_id,
            "synced_at": sync_time,
            "data_synced": data,
            "note": "[MOCK] Ban ghi moi KHONG duoc tao that tren CRM.",
        }


@register_tool(
    name="get_crm_record",
    description=(
        "Tra cuu ban ghi tren CRM theo entity type va entity id. "
        "Tra ve thong tin dong bo: crm_id, thoi gian sync, trang thai."
    ),
    risk_level="read_only",
    required_permission="view_crm",
    input_schema={
        "type": "object",
        "properties": {
            "entity_type": {
                "type": "string",
                "enum": ["student", "lead"],
                "description": "Loai entity: student hoac lead",
            },
            "entity_id": {
                "type": "string",
                "description": "Ma entity, vi du: STU001",
            },
        },
        "required": ["entity_type", "entity_id"],
    },
)
def get_crm_record(entity_type: str, entity_id: str) -> dict:
    """Tra cứu bản ghi CRM."""
    valid_types = ["student", "lead"]
    if entity_type not in valid_types:
        return {
            "found": False,
            "error": f"Entity type '{entity_type}' khong hop le. Chon: {valid_types}",
        }

    record = CRM_RECORDS.get(entity_type, {}).get(entity_id)
    if not record:
        return {
            "found": False,
            "entity_type": entity_type,
            "entity_id": entity_id,
            "message": f"Khong tim thay ban ghi CRM cho {entity_type}/{entity_id}",
        }

    return {
        "found": True,
        "entity_type": entity_type,
        "entity_id": entity_id,
        **record,
    }
