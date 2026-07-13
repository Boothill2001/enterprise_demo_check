"""
Reporting Tools — Tạo báo cáo vận hành.

WHY automated reporting?
- Manager dành 2-3 giờ/tuần tổng hợp report thủ công.
- Agent tự tổng hợp data → highlight anomalies → đề xuất actions.
- Giống BI (Business Intelligence) nhưng interactive — hỏi follow-up được.

PHỎNG VẤN: "Agent-generated report khác BI dashboard sao?"
→ Dashboard: reactive (người xem phải tự đọc).
  Agent report: proactive (highlight bất thường, đề xuất hành động).
  Agent có thể giải thích "Tại sao churn tăng?" — dashboard không.
"""

from datetime import datetime

from app.tools.mock_data import (
    LEADS,
    MENTORS,
    STUDENTS,
    SUPPORT_TICKETS,
    WEEKLY_METRICS,
)
from app.tools.registry import register_tool


@register_tool(
    name="get_weekly_metrics",
    description=(
        "Lay chi so van hanh tong hop hang tuan: "
        "so hoc vien, ti le active, churn risk, "
        "support tickets, leads, doanh thu. "
        "Dung de tao bao cao hoac theo doi suc khoe trung tam."
    ),
    risk_level="read_only",
    required_permission="view_metrics",
    input_schema={
        "type": "object",
        "properties": {},
    },
)
def get_weekly_metrics() -> dict:
    """
    Trả về metrics tổng hợp hàng tuần.

    WHY pre-aggregated?
    → Agent không cần tự tính từ raw data.
      Production: query từ data warehouse (BigQuery, Redshift).
    """
    metrics = dict(WEEKLY_METRICS)

    # Tính thêm derived metrics
    total = metrics["total_students"]
    active = metrics["active_students"]
    metrics["inactive_students"] = total - active
    metrics["active_rate"] = round(active / total, 2) if total > 0 else 0
    metrics["revenue_achievement"] = round(
        metrics["revenue_this_week_vnd"] / metrics["revenue_target_vnd"], 2
    ) if metrics["revenue_target_vnd"] > 0 else 0
    metrics["ticket_resolution_rate"] = round(
        metrics["resolved_tickets"] / metrics["total_support_tickets"], 2
    ) if metrics["total_support_tickets"] > 0 else 0

    return metrics


@register_tool(
    name="generate_ops_report",
    description=(
        "Tao bao cao van hanh co cau truc cho team cu the "
        "(support, sales, management). Bao gom: tom tat, "
        "chi so chinh, bat thuong (anomalies), de xuat, "
        "va danh sach hanh dong can thuc hien."
    ),
    risk_level="read_only",
    required_permission="view_metrics",
    input_schema={
        "type": "object",
        "properties": {
            "team": {
                "type": "string",
                "enum": ["support", "sales", "management", "all"],
                "description": "Team nhan bao cao",
            }
        },
        "required": ["team"],
    },
)
def generate_ops_report(team: str) -> dict:
    """
    Tạo báo cáo vận hành có cấu trúc.

    WHY structured report thay vì free-text?
    → Agent có thể dùng từng section để trả lời follow-up questions.
      Frontend render sections thành UI components.
      Dễ so sánh report giữa các tuần.
    """
    valid_teams = ["support", "sales", "management", "all"]
    if team not in valid_teams:
        return {
            "success": False,
            "error": f"Team '{team}' khong hop le. Chon: {valid_teams}",
        }

    metrics = dict(WEEKLY_METRICS)
    report_date = datetime.now().strftime("%Y-%m-%d")

    # --- Summary ---
    summary = _generate_summary(metrics)

    # --- Key Metrics (filtered by team) ---
    key_metrics = _get_key_metrics(team, metrics)

    # --- Anomalies ---
    anomalies = _detect_anomalies(metrics)

    # --- Recommendations ---
    recommendations = _generate_recommendations(team, metrics, anomalies)

    # --- Action Items ---
    action_items = _generate_action_items(team, anomalies)

    return {
        "success": True,
        "report_date": report_date,
        "report_week": metrics.get("report_week", "unknown"),
        "team": team,
        "sections": {
            "summary": summary,
            "key_metrics": key_metrics,
            "anomalies": anomalies,
            "recommendations": recommendations,
            "action_items": action_items,
        },
    }


def _generate_summary(metrics: dict) -> str:
    """Tạo tóm tắt ngắn gọn về tình hình tuần."""
    active_rate = (
        metrics["active_students"] / metrics["total_students"] * 100
        if metrics["total_students"] > 0
        else 0
    )
    revenue_pct = (
        metrics["revenue_this_week_vnd"] / metrics["revenue_target_vnd"] * 100
        if metrics["revenue_target_vnd"] > 0
        else 0
    )

    return (
        f"Tuan {metrics.get('report_week', 'N/A')}: "
        f"{metrics['total_students']} hoc vien tong, "
        f"{metrics['active_students']} active ({active_rate:.0f}%). "
        f"{metrics['churn_risk_count']} hoc vien co rui ro churn. "
        f"Doanh thu dat {revenue_pct:.0f}% muc tieu. "
        f"{metrics['total_support_tickets']} ticket ho tro, "
        f"{metrics['resolved_tickets']} da giai quyet."
    )


def _get_key_metrics(team: str, metrics: dict) -> list[dict]:
    """Lọc metrics quan trọng theo team."""
    all_metrics = [
        {
            "name": "Active Students",
            "value": metrics["active_students"],
            "total": metrics["total_students"],
            "unit": "hoc vien",
            "teams": ["support", "management", "all"],
        },
        {
            "name": "Churn Risk",
            "value": metrics["churn_risk_count"],
            "threshold": 5,
            "unit": "hoc vien",
            "status": "warning" if metrics["churn_risk_count"] > 5 else "ok",
            "teams": ["support", "management", "all"],
        },
        {
            "name": "Avg Satisfaction",
            "value": metrics["avg_satisfaction_score"],
            "threshold": 4.0,
            "unit": "/5",
            "status": "ok" if metrics["avg_satisfaction_score"] >= 4.0 else "warning",
            "teams": ["support", "management", "all"],
        },
        {
            "name": "Ticket Resolution Rate",
            "value": round(metrics["resolved_tickets"] / metrics["total_support_tickets"] * 100, 1)
            if metrics["total_support_tickets"] > 0 else 0,
            "threshold": 85,
            "unit": "%",
            "teams": ["support", "management", "all"],
        },
        {
            "name": "Qualified Leads",
            "value": metrics["qualified_leads"],
            "total": metrics["total_leads"],
            "unit": "leads",
            "teams": ["sales", "management", "all"],
        },
        {
            "name": "Conversion Rate",
            "value": metrics["conversion_rate"] * 100,
            "threshold": 15,
            "unit": "%",
            "teams": ["sales", "management", "all"],
        },
        {
            "name": "Revenue vs Target",
            "value": metrics["revenue_this_week_vnd"],
            "target": metrics["revenue_target_vnd"],
            "unit": "VND",
            "teams": ["sales", "management", "all"],
        },
        {
            "name": "Mentor Utilization",
            "value": metrics["mentor_utilization_rate"] * 100,
            "threshold": 80,
            "unit": "%",
            "teams": ["management", "all"],
        },
    ]

    return [m for m in all_metrics if team in m.get("teams", ["all"])]


def _detect_anomalies(metrics: dict) -> list[dict]:
    """
    Phát hiện bất thường trong metrics.

    WHY rule-based anomaly detection?
    → Đơn giản, transparent. Production dùng statistical methods
      (z-score, IQR) hoặc ML (isolation forest).
    """
    anomalies: list[dict] = []

    # Churn risk cao bất thường
    if metrics["churn_risk_count"] > 5:
        anomalies.append({
            "type": "churn_risk_high",
            "severity": "high",
            "message": f"So hoc vien co rui ro churn ({metrics['churn_risk_count']}) VUOT NGUONG (>5)",
            "impact": "Co the mat them hoc vien trong tuan toi",
        })

    # Doanh thu dưới target
    if metrics["revenue_this_week_vnd"] < metrics["revenue_target_vnd"] * 0.9:
        anomalies.append({
            "type": "revenue_below_target",
            "severity": "medium",
            "message": "Doanh thu dat duoi 90% muc tieu",
            "impact": "Can tang cuong hoat dong sales",
        })

    # Churned this week > 0
    if metrics.get("churned_this_week", 0) > 0:
        anomalies.append({
            "type": "students_churned",
            "severity": "medium",
            "message": f"{metrics['churned_this_week']} hoc vien da nghi hoc tuan nay",
            "impact": "Can phan tich nguyen nhan va cai thien retention",
        })

    # Avg satisfaction thấp
    if metrics["avg_satisfaction_score"] < 4.0:
        anomalies.append({
            "type": "low_satisfaction",
            "severity": "high",
            "message": f"Diem hai long trung binh ({metrics['avg_satisfaction_score']}) THAP",
            "impact": "Anh huong den retention va referral",
        })

    return anomalies


def _generate_recommendations(
    team: str, metrics: dict, anomalies: list[dict]
) -> list[str]:
    """Đề xuất hành động dựa trên anomalies và team."""
    recs: list[str] = []

    # Recommendations dựa trên anomalies
    for anomaly in anomalies:
        if anomaly["type"] == "churn_risk_high":
            recs.append(
                "Chay churn risk assessment cho tat ca hoc vien co risk. "
                "Uu tien lien he nhung hoc vien inactive > 7 ngay."
            )
        elif anomaly["type"] == "revenue_below_target":
            recs.append(
                "Tang cuong follow-up leads grade A va B. "
                "Xem xet chuong trinh khuyen mai ngan han."
            )
        elif anomaly["type"] == "students_churned":
            recs.append(
                "Phan tich exit survey cua hoc vien nghi hoc. "
                "Tim nguyen nhan chung de cai thien."
            )

    # Recommendations theo team
    if team in ("support", "all"):
        if metrics["total_support_tickets"] - metrics["resolved_tickets"] > 5:
            recs.append(
                "Con nhieu ticket chua xu ly. Can phan bo them nhan su ho tro."
            )
    if team in ("sales", "all"):
        if metrics["conversion_rate"] < 0.15:
            recs.append(
                "Ti le conversion thap. Review lai quy trinh sales va pitch deck."
            )

    if not recs:
        recs.append("Khong co van de lon. Tiep tuc duy tri hoat dong hien tai.")

    return recs


def _generate_action_items(team: str, anomalies: list[dict]) -> list[dict]:
    """Tạo danh sách action items cụ thể."""
    items: list[dict] = []

    for i, anomaly in enumerate(anomalies, 1):
        priority = "P1" if anomaly["severity"] == "high" else "P2"
        items.append({
            "id": f"ACTION-{i:03d}",
            "priority": priority,
            "description": anomaly["message"],
            "assigned_to": team if team != "all" else "management",
            "due": "trong 24 gio" if priority == "P1" else "trong 3 ngay",
            "status": "pending",
        })

    if not items:
        items.append({
            "id": "ACTION-000",
            "priority": "P3",
            "description": "Review metrics va chuan bi cho tuan ke tiep",
            "assigned_to": team,
            "due": "cuoi tuan",
            "status": "pending",
        })

    return items
