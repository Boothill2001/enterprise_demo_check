"""
Mock data cho toàn bộ hệ thống EdTech Operations.

WHY mock data thay vì database thật?
- Demo cho interviewer mà KHÔNG cần setup database.
- Data được thiết kế có chủ đích: STU001 có dấu hiệu churn rõ ràng,
  STU002 là học sinh tốt → interviewer thấy agent xử lý 2 trường hợp
  khác nhau ra sao.

PHỎNG VẤN: "Tại sao không dùng random data?"
→ Random data không có pattern → agent không có gì để phát hiện.
  Mock data có "câu chuyện" (story) → demo thuyết phục hơn.

PHỎNG VẤN: "Production thì data ở đâu?"
→ Thay mock dict bằng database query (SQLAlchemy/Prisma).
  Interface giữ nguyên, chỉ đổi implementation (Strategy Pattern).
"""

from datetime import datetime, timedelta

# ============================================================================
# STUDENTS — Dữ liệu học viên
# ============================================================================
# WHY thiết kế 3 profiles khác nhau?
# - STU001: Có RỦI RO churn (inactive lâu, điểm thấp, nợ học phí)
#   → Agent phải phát hiện và đề xuất can thiệp
# - STU002: Học viên tốt → Agent xác nhận "không cần lo"
# - STU003: Trung bình → Edge case cho scoring algorithm
STUDENTS: dict[str, dict] = {
    "STU001": {
        "id": "STU001",
        "name": "Nguyen An",
        "email": "an@example.com",
        "phone": "0901234567",
        "org_id": "org_001",
        "mentor_id": "MEN001",
        "status": "active",
        "enrolled_date": "2024-01-15",
        # 12 ngày trước → trigger churn risk (>5 ngày theo policy)
        "last_active": (datetime.now() - timedelta(days=12)).strftime("%Y-%m-%d"),
        "attendance_rate": 0.65,  # Thấp — dưới ngưỡng 80%
        "avg_grade": 6.5,        # Trung bình yếu
        "payment_status": "overdue",  # Nợ học phí
        "course_id": "COURSE_PYTHON_01",
        "parent_email": "phu_huynh_an@example.com",
        "age": 16,  # Dưới 18 → cần approval gửi tin nhắn phụ huynh
    },
    "STU002": {
        "id": "STU002",
        "name": "Tran Binh",
        "email": "binh@example.com",
        "phone": "0912345678",
        "org_id": "org_001",
        "mentor_id": "MEN001",
        "status": "active",
        "enrolled_date": "2024-02-01",
        # 1 ngày trước → active gần đây, không có risk
        "last_active": (datetime.now() - timedelta(days=1)).strftime("%Y-%m-%d"),
        "attendance_rate": 0.92,  # Cao — trên ngưỡng
        "avg_grade": 8.5,        # Giỏi
        "payment_status": "paid",
        "course_id": "COURSE_PYTHON_01",
        "parent_email": "phu_huynh_binh@example.com",
        "age": 22,  # Trên 18 → không cần approval phụ huynh
    },
    "STU003": {
        "id": "STU003",
        "name": "Le Chi",
        "email": "chi@example.com",
        "phone": "0923456789",
        "org_id": "org_002",
        "mentor_id": "MEN002",
        "status": "active",
        "enrolled_date": "2024-03-01",
        # 6 ngày trước → vừa chạm ngưỡng churn risk (>5 ngày)
        "last_active": (datetime.now() - timedelta(days=6)).strftime("%Y-%m-%d"),
        "attendance_rate": 0.78,  # Gần ngưỡng 80%
        "avg_grade": 7.2,        # Trung bình khá
        "payment_status": "paid",
        "course_id": "COURSE_DATA_01",
        "parent_email": "phu_huynh_chi@example.com",
        "age": 17,  # Dưới 18
    },
}

# ============================================================================
# PROGRESS HISTORY — Lịch sử tiến độ học tập
# ============================================================================
# WHY cần progress history?
# Agent dùng data này để phân tích TREND (xu hướng):
# - STU001: Trend đi xuống → absent → gap (không có entry sau April 1)
# - STU002: Ổn định, điểm cao
# - STU003: Lên xuống thất thường
#
# PHỎNG VẤN: "Agent phát hiện anomaly bằng cách nào?"
# → Nhìn gap giữa entries + trend điểm số + attendance pattern
PROGRESS_HISTORY: dict[str, list[dict]] = {
    "STU001": [
        {"date": "2024-03-10", "type": "lesson", "status": "completed", "score": 7.5,
         "topic": "Python Basics"},
        {"date": "2024-03-15", "type": "assignment", "status": "completed", "score": 7.0,
         "topic": "Variables & Data Types"},
        {"date": "2024-03-20", "type": "lesson", "status": "completed", "score": 6.5,
         "topic": "Control Flow"},
        {"date": "2024-03-25", "type": "lesson", "status": "completed", "score": 7.0,
         "topic": "Functions"},
        {"date": "2024-03-28", "type": "assignment", "status": "late", "score": 5.5,
         "topic": "Functions Practice"},
        {"date": "2024-04-01", "type": "lesson", "status": "absent", "score": 0,
         "topic": "OOP Introduction"},
        # Không có entry sau April 1 — đây là "gap" mà agent phải phát hiện
        # 12 ngày không hoạt động = dấu hiệu churn nghiêm trọng
    ],
    "STU002": [
        {"date": "2024-03-10", "type": "lesson", "status": "completed", "score": 9.0,
         "topic": "Python Basics"},
        {"date": "2024-03-15", "type": "assignment", "status": "completed", "score": 8.5,
         "topic": "Variables & Data Types"},
        {"date": "2024-03-20", "type": "lesson", "status": "completed", "score": 8.0,
         "topic": "Control Flow"},
        {"date": "2024-03-25", "type": "lesson", "status": "completed", "score": 9.0,
         "topic": "Functions"},
        {"date": "2024-03-28", "type": "assignment", "status": "completed", "score": 8.5,
         "topic": "Functions Practice"},
        {"date": "2024-04-01", "type": "lesson", "status": "completed", "score": 9.5,
         "topic": "OOP Introduction"},
        {"date": "2024-04-05", "type": "assignment", "status": "completed", "score": 9.0,
         "topic": "OOP Practice"},
        {"date": "2024-04-10", "type": "lesson", "status": "completed", "score": 8.5,
         "topic": "File I/O"},
    ],
    "STU003": [
        {"date": "2024-03-15", "type": "lesson", "status": "completed", "score": 7.0,
         "topic": "Data Fundamentals"},
        {"date": "2024-03-20", "type": "assignment", "status": "late", "score": 6.0,
         "topic": "SQL Basics"},
        {"date": "2024-03-25", "type": "lesson", "status": "completed", "score": 8.0,
         "topic": "Pandas Introduction"},
        {"date": "2024-03-28", "type": "lesson", "status": "absent", "score": 0,
         "topic": "Data Cleaning"},
        {"date": "2024-04-02", "type": "assignment", "status": "completed", "score": 7.5,
         "topic": "Pandas Practice"},
        {"date": "2024-04-07", "type": "lesson", "status": "completed", "score": 7.0,
         "topic": "Visualization"},
        # Có entry gần đây nhưng lên xuống → medium risk
    ],
}

# ============================================================================
# MENTORS — Dữ liệu mentor (giảng viên/cố vấn)
# ============================================================================
# WHY cần mentor data?
# Agent kiểm tra workload trước khi assign thêm học viên.
# MEN001 có 12/15 slots → còn chỗ nhưng gần đầy.
# MEN002 có 8/10 slots → tỉ lệ workload cao hơn (80%).
MENTORS: dict[str, dict] = {
    "MEN001": {
        "id": "MEN001",
        "name": "Pham Duc",
        "email": "duc.pham@edtech.com",
        "current_students": 12,
        "max_students": 15,
        "assigned_students": ["STU001", "STU002"],
        "specialization": "Python, Web Development",
        "rating": 4.5,
        "org_id": "org_001",
    },
    "MEN002": {
        "id": "MEN002",
        "name": "Vo Linh",
        "email": "linh.vo@edtech.com",
        "current_students": 8,
        "max_students": 10,
        "assigned_students": ["STU003"],
        "specialization": "Data Science, ML",
        "rating": 4.8,
        "org_id": "org_002",
    },
    "MEN003": {
        "id": "MEN003",
        "name": "Hoang Mai",
        "email": "mai.hoang@edtech.com",
        "current_students": 5,
        "max_students": 15,
        "assigned_students": [],
        "specialization": "DevOps, Cloud",
        "rating": 4.2,
        "org_id": "org_001",
    },
}

# ============================================================================
# LEADS — Dữ liệu lead (khách hàng tiềm năng)
# ============================================================================
# WHY lead scoring?
# Đội sales cần biết lead nào nên ưu tiên gọi trước.
# Agent tính điểm dựa trên nhiều yếu tố → giống ML feature engineering.
#
# PHỎNG VẤN: "Lead scoring khác gì ML model?"
# → Cùng concept (weighted features), nhưng rule-based thì transparent,
#   dễ explain cho business. ML model thì accurate hơn nhưng black-box.
LEADS: dict[str, dict] = {
    "LEAD001": {
        "id": "LEAD001",
        "name": "Tran Bach",
        "email": "bach.tran@gmail.com",
        "phone": "0934567890",
        "source": "website",          # Nguồn tìm đến
        "inquiry_date": "2024-04-10",
        "interest_level": "high",      # high/medium/low
        "budget": "medium",            # high/medium/low
        "previous_education": "university",  # university/college/self_taught/none
        "age": 25,
        "response_time_hours": 2,      # Phản hồi nhanh = lead chất lượng cao
        "notes": "Muon hoc Python de chuyen nganh sang AI",
    },
    "LEAD002": {
        "id": "LEAD002",
        "name": "Nguyen Dung",
        "email": "dung.nguyen@yahoo.com",
        "phone": "0945678901",
        "source": "referral",
        "inquiry_date": "2024-04-08",
        "interest_level": "medium",
        "budget": "high",
        "previous_education": "college",
        "age": 30,
        "response_time_hours": 8,
        "notes": "Duoc ban gioi thieu, muon hoc Data Science",
    },
    "LEAD003": {
        "id": "LEAD003",
        "name": "Pham Giang",
        "email": "giang.pham@hotmail.com",
        "phone": "0956789012",
        "source": "facebook_ad",
        "inquiry_date": "2024-04-12",
        "interest_level": "low",
        "budget": "low",
        "previous_education": "self_taught",
        "age": 19,
        "response_time_hours": 48,  # Phản hồi chậm = ít quan tâm
        "notes": "Click quang cao, hoi gia roi khong reply",
    },
}

# ============================================================================
# SUPPORT TICKETS — Phiếu hỗ trợ
# ============================================================================
# WHY cần support tickets?
# Agent QA (Quality Assurance) phân tích chất lượng hỗ trợ:
# - T001: Đã resolve nhưng satisfaction thấp → agent flag vấn đề
# - T002: Chưa resolve, đang mở → agent kiểm tra SLA
# - T003: Resolve tốt, satisfaction cao → benchmark
SUPPORT_TICKETS: dict[str, dict] = {
    "T001": {
        "id": "T001",
        "student_id": "STU001",
        "agent_id": "AGT001",
        "agent_name": "Hoang Nam",
        "subject": "Khong truy cap duoc khoa hoc",
        "description": "Hoc vien bao khong vao duoc platform tu 2 ngay truoc",
        "status": "resolved",
        "priority": "high",
        "created_at": "2024-03-30 09:00:00",
        "resolved_at": "2024-03-30 13:00:00",
        "resolution_time_hours": 4,
        "satisfaction_score": 3,  # 1-5, thấp vì phải chờ lâu
        "category": "technical",
        "resolution_notes": "Reset password va cap lai quyen truy cap",
    },
    "T002": {
        "id": "T002",
        "student_id": "STU003",
        "agent_id": "AGT002",
        "agent_name": "Le Thanh",
        "subject": "Hoi ve lich hoc thay doi",
        "description": "Hoc vien muon doi lich hoc sang buoi toi",
        "status": "open",
        "priority": "medium",
        "created_at": "2024-04-10 14:00:00",
        "resolved_at": None,
        "resolution_time_hours": None,
        "satisfaction_score": None,
        "category": "schedule",
        "resolution_notes": None,
    },
    "T003": {
        "id": "T003",
        "student_id": "STU002",
        "agent_id": "AGT001",
        "agent_name": "Hoang Nam",
        "subject": "Xin tai lieu bo sung",
        "description": "Hoc vien muon tai lieu them ve OOP",
        "status": "resolved",
        "priority": "low",
        "created_at": "2024-04-05 10:00:00",
        "resolved_at": "2024-04-05 10:30:00",
        "resolution_time_hours": 0.5,
        "satisfaction_score": 5,  # Rất hài lòng
        "category": "content",
        "resolution_notes": "Gui link tai lieu OOP nang cao",
    },
}

# ============================================================================
# CALL TRANSCRIPTS — Bản ghi cuộc gọi hỗ trợ
# ============================================================================
# WHY cần transcripts?
# Agent QA phân tích ngôn ngữ để chấm điểm:
# - Có chào hỏi lịch sự không? (greeting_score)
# - Có thể hiện sự đồng cảm không? (empathy_score)
# - Có giải quyết được vấn đề không? (resolution_score)
#
# PHỎNG VẤN: "Production thì transcript từ đâu?"
# → Speech-to-text (Whisper/Google STT) → lưu vào DB → agent query.
CALL_TRANSCRIPTS: dict[str, str] = {
    "T001": (
        "Agent: Xin chao, em la Nam, em co the giup gi cho anh/chi a?\n"
        "Student: Em khong vao duoc khoa hoc, no bao loi gi do.\n"
        "Agent: De em kiem tra ngay a. Anh/chi cho em xin ma hoc vien.\n"
        "Student: STU001.\n"
        "Agent: Da, em thay tai khoan bi khoa do mat khau sai nhieu lan. "
        "Em se reset lai mat khau cho anh/chi nhe.\n"
        "Student: Uh, nhanh len nhe, em dang can nop bai.\n"
        "Agent: Da em hieu, em dang xu ly... Xong roi a, anh/chi thu dang nhap lai.\n"
        "Student: OK duoc roi, cam on.\n"
        "Agent: Da, anh/chi can gi them cu lien he nhe. Chuc anh/chi hoc tot a."
    ),
    "T002": (
        "Agent: Xin chao, em la Thanh, em co the giup gi a?\n"
        "Student: Em muon doi lich hoc sang buoi toi duoc khong?\n"
        "Agent: De em kiem tra lich lop buoi toi con cho khong a.\n"
        "Student: Uh, vi em di lam ban ngay nen khong hoc duoc.\n"
        "Agent: Em hieu roi a. Hien tai lop buoi toi dang day, "
        "em se lien he mentor de sap xep cho anh/chi.\n"
        "Student: Bao lau thi biet ket qua?\n"
        "Agent: Du kien trong 2 ngay lam viec a. Em se goi lai bao ket qua.\n"
        "Student: OK, cam on em."
    ),
    "T003": (
        "Agent: Xin chao, em la Nam tu bo phan ho tro a.\n"
        "Student: Em can them tai lieu ve OOP, co gi hay khong?\n"
        "Agent: Da co a! Em gui link ngay cho anh/chi nhe. "
        "Day la tai lieu OOP co bai tap thuc hanh kem theo.\n"
        "Student: Tuyet voi, cam on em nhieu!\n"
        "Agent: Da khong co gi a. Anh/chi hoc xong neu can ho tro gi "
        "them cu nhan tin hoac goi cho em nhe. Chuc anh/chi hoc vui!"
    ),
}

# ============================================================================
# POLICIES — Chính sách vận hành
# ============================================================================
# WHY cần policies trong data?
# Agent tra cứu policy để trả lời câu hỏi từ support/mentor.
# Keyword search giống mini search engine.
#
# PHỎNG VẤN: "Nếu policy nhiều thì sao?"
# → Dùng vector search (embedding) thay vì keyword match.
#   RAG (Retrieval Augmented Generation) pattern.
POLICIES: dict[str, str] = {
    "progress_update": (
        "Hoc vien phai nhan duoc cap nhat tien do moi 7 ngay. "
        "Neu khong co cap nhat, bo phan ho tro phai lien he mentor "
        "trong vong 24 gio de kiem tra tinh hinh."
    ),
    "parent_communication": (
        "Tin nhan gui phu huynh can duoc manager phe duyet truoc "
        "doi voi hoc vien duoi 18 tuoi. Noi dung phai bao gom: "
        "tinh hinh hoc tap, diem manh, va de xuat cai thien."
    ),
    "churn_intervention": (
        "Hoc vien khong hoat dong qua 5 ngay se tu dong kich hoat "
        "danh gia rui ro churn. Quy trinh: 1) Kiem tra ly do vang mat, "
        "2) Lien he hoc vien qua dien thoai, 3) De xuat giai phap "
        "(doi lich, ho tro them, giam hoc phi tam thoi)."
    ),
    "refund_policy": (
        "Hoan tien 100% trong 7 ngay dau. Sau 7 ngay, hoan 50% neu "
        "hoc vien chua hoan thanh qua 30% khoa hoc. Khong hoan tien "
        "sau khi hoan thanh 50% khoa hoc."
    ),
    "escalation_procedure": (
        "Ticket chua duoc xu ly sau 4 gio phai tu dong escalate len "
        "manager. Ticket priority 'high' phai duoc phan hoi trong 1 gio. "
        "Moi escalation phai co ghi chu ly do va cac buoc da thu."
    ),
    "data_privacy": (
        "Thong tin ca nhan hoc vien chi duoc truy cap boi nhan vien "
        "co quyen tuong ung. Khong chia se thong tin hoc vien giua "
        "cac to chuc (org). Mentor chi thay thong tin hoc vien duoc "
        "phan cong cho minh."
    ),
    "payment_followup": (
        "Hoc phi qua han 7 ngay: gui email nhac nho tu dong. "
        "Qua han 14 ngay: goi dien lien he. "
        "Qua han 30 ngay: tam dinh chi tai khoan va bao manager."
    ),
    "quality_standards": (
        "Moi cuoc goi ho tro phai dat toi thieu 7/10 diem chat luong. "
        "Tieu chi: chao hoi lich su, giai quyet van de, thoi gian phan hoi, "
        "va the hien su dong cam. Agent duoi 6/10 phai duoc dao tao lai."
    ),
}

# ============================================================================
# WEEKLY METRICS — Chỉ số vận hành hàng tuần
# ============================================================================
# WHY weekly metrics?
# Manager dùng để theo dõi sức khỏe tổng thể của trung tâm.
# Agent tổng hợp và highlight anomalies.
WEEKLY_METRICS: dict[str, object] = {
    "report_week": "2024-W14",
    "total_students": 150,
    "active_students": 132,
    "new_enrollments": 8,
    "churn_risk_count": 8,
    "churned_this_week": 2,
    "avg_attendance_rate": 0.82,
    "avg_grade": 7.8,
    "total_support_tickets": 45,
    "resolved_tickets": 38,
    "avg_resolution_time_hours": 3.2,
    "avg_satisfaction_score": 4.1,
    "total_leads": 25,
    "qualified_leads": 12,
    "conversion_rate": 0.18,
    "revenue_this_week_vnd": 45_000_000,
    "revenue_target_vnd": 50_000_000,
    "mentor_utilization_rate": 0.76,
}

# ============================================================================
# CRM RECORDS — Dữ liệu CRM (mock)
# ============================================================================
# WHY CRM sync?
# Nhiều EdTech dùng CRM riêng (Salesforce, HubSpot).
# Agent cần sync data giữa internal system và CRM.
CRM_RECORDS: dict[str, dict[str, dict]] = {
    "student": {
        "STU001": {
            "crm_id": "CRM-S-001",
            "synced_at": "2024-04-01 10:00:00",
            "crm_status": "at_risk",
            "last_contact": "2024-03-30",
        },
        "STU002": {
            "crm_id": "CRM-S-002",
            "synced_at": "2024-04-10 08:00:00",
            "crm_status": "active",
            "last_contact": "2024-04-10",
        },
    },
    "lead": {
        "LEAD001": {
            "crm_id": "CRM-L-001",
            "synced_at": "2024-04-10 14:00:00",
            "crm_status": "hot",
            "assigned_sales": "Nguyen Minh",
        },
        "LEAD002": {
            "crm_id": "CRM-L-002",
            "synced_at": "2024-04-08 16:00:00",
            "crm_status": "warm",
            "assigned_sales": "Tran Hoa",
        },
    },
}

# ============================================================================
# FOLLOWUP TASKS — Task log (lưu tasks đã tạo trong session)
# ============================================================================
# WHY mutable list?
# Khi agent tạo followup task, cần lưu lại để demo.
# Production: lưu vào database. Mock: lưu trong memory.
FOLLOWUP_TASKS: list[dict] = []

# Counter cho task ID
_task_counter: int = 0


def get_next_task_id() -> str:
    """Tạo task ID tự tăng."""
    global _task_counter
    _task_counter += 1
    return f"TASK{_task_counter:04d}"
