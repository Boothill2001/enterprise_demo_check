# Tutorial Tiếng Việt — Hiểu Hệ Thống Từ A-Z

> Dành cho người chưa biết gì. Đọc xong + chạy thử = hiểu.

---

## 1. Tổng Quan: Hệ Thống Này Làm Gì?

Hình dung bạn làm ở 1 công ty giáo dục. Có 150 học viên, 10 mentor, 5 support agents.

**Vấn đề:** Mỗi ngày support nhận 50+ câu hỏi:
- "Tại sao student X không có update?"
- "Score lead này bao nhiêu?"  
- "Chất lượng support ticket này thế nào?"
- "Generate report tuần cho team"

**Trước khi có AI:** Support mở 5 tabs (CRM, LMS, email, spreadsheet, Slack), copy-paste data, tự phân tích, tự viết response. Mất 15-30 phút/câu hỏi.

**Sau khi có AI Agent:** Support nhập câu hỏi → Agent TỰ ĐỘNG:
1. Hiểu câu hỏi thuộc loại nào
2. Lên kế hoạch cần lấy data từ đâu
3. Gọi các tools lấy data
4. Phân tích data
5. Đề xuất hành động
6. Nếu hành động nhạy cảm → chờ human approve
7. Trả lời với đầy đủ dẫn chứng

Mất **2-5 giây** thay vì 15-30 phút.

---

## 2. Khi User Click "Run Agent" — Chuyện Gì Xảy Ra?

### Bước 1: Frontend gửi request

User click nút → JavaScript tạo JSON:
```json
{
  "query": "Kiểm tra tại sao student Nguyen An không có update 7 ngày",
  "user_role": "support",
  "user_id": "user_001",
  "org_id": "org_001",
  "student_id": "STU001",
  "simulate_failure": "none"
}
```

JavaScript gửi JSON này qua `fetch('/api/run', {method: 'POST', body: JSON.stringify(data)})`.

**Ví dụ đời thường:** Giống bạn gọi món ở nhà hàng. JSON = phiếu order. Bồi bàn (Frontend) gửi phiếu cho bếp (Backend).

---

### Bước 2: FastAPI nhận request

File `app/api/routes.py`:
```python
@router.post("/api/run")
async def run_agent(request: AgentRequest):
    ...
```

FastAPI tự động:
1. Parse JSON string → Python dict
2. Map vào `AgentRequest` class
3. Gọi Pydantic validate

**Ví dụ đời thường:** Bếp nhận phiếu → kiểm tra: có tên món không? Số lượng hợp lệ không?

---

### Bước 3: Pydantic validate data

File `app/schemas/request.py`:
```python
class AgentRequest(BaseModel):
    query: str = Field(..., min_length=5, max_length=1000)
    user_role: UserRole  # phải là 1 trong 4 giá trị
    student_id: Optional[str]
```

Nếu `query = ""` (rỗng) → Pydantic trả lỗi:
```json
{
  "detail": [{"loc": ["body", "query"], "msg": "String should have at least 5 characters"}]
}
```

**Tại sao quan trọng?** Không validate → query rỗng đi vào agent → agent confused → trả lời vô nghĩa → mất thời gian + tiền API.

---

### Bước 4: Tạo run_id và trace_id

```python
run_id = "run_a1b2c3d4"    # Unique ID cho lần chạy này
trace_id = "trace_x1y2z3"  # ID để track xuyên suốt system
```

**Tại sao cần?** 
- Khi có bug → search log bằng run_id → thấy CHÍNH XÁC chuyện gì xảy ra
- Giống số biên nhận khi gửi bưu phẩm → track được ở đâu rồi

---

### Bước 5-14: LangGraph chạy (chi tiết ở Section 3)

---

### Bước cuối: Response trả về frontend

```json
{
  "run_id": "run_a1b2c3d4",
  "trace_id": "trace_x1y2z3",
  "status": "completed",
  "intent": "investigation",
  "risk_level": "low",
  "final_answer": "Student Nguyen An inactive 12 ngày. Churn risk: HIGH (0.78). Đề xuất: liên hệ mentor Pham D ngay.",
  "events": [...],  // 10 steps đã chạy
  "total_latency_ms": 234,
  "estimated_cost_usd": 0.0012
}
```

Frontend nhận → render timeline (mỗi step 1 card) + hiện final answer.

---

## 3. LangGraph — Trái Tim Của Agent

### State là gì?

State = "bộ nhớ ngắn hạn" của agent trong 1 lần chạy.

Giống bạn đi siêu thị với 1 tờ giấy ghi chép:
- ☐ Mua rau
- ☐ Mua thịt  
- ✓ Đã check giá

Agent có tờ giấy tương tự:
```python
state = {
    "query": "Check student Nguyen An...",
    "intent": "",           # chưa biết
    "plan": [],             # chưa có kế hoạch
    "tool_results": [],     # chưa có kết quả
    "final_answer": "",     # chưa có câu trả lời
}
```

Mỗi node đọc state → xử lý → GHI THÊM vào state.

---

### Node là gì?

Node = 1 bước xử lý. Giống 1 nhân viên trong dây chuyền sản xuất.

```python
def classify_intent(state):
    query = state["query"]
    # Phân tích query...
    return {"intent": "investigation"}  # chỉ return fields CẦN UPDATE
```

LangGraph tự merge: `state["intent"] = "investigation"`.

---

### Edge là gì?

Edge = "sau bước A thì đến bước B".

```python
graph.add_edge("classify_intent", "classify_risk")
# Sau khi classify intent XONG → chạy classify risk
```

---

### Conditional Edge là gì?

"Nếu...thì đi đường A, không thì đi đường B."

```python
def route_after_decision(state):
    if state["needs_approval"]:
        return "wait_for_approval"  # Cần approve → đi đường approval
    return "generate_response"      # Không cần → đi thẳng đến response

graph.add_conditional_edges("decision_gate", route_after_decision)
```

**Ví dụ đời thường:** Giao hàng. Nếu COD → thu tiền trước. Nếu đã thanh toán → giao luôn.

---

## 4. Tool Calling — Agent Gọi Hàm

### Khái niệm

Agent KHÔNG biết data. Nó phải "gọi điện" hỏi các bộ phận.

Giống manager mới đến: không biết gì → gọi HR "cho tôi info nhân viên X" → gọi kế toán "cho tôi số liệu Y".

```python
# Agent quyết định gọi tool nào:
plan = [
    {"tool": "get_student_profile", "args": {"student_id": "STU001"}},
    {"tool": "get_progress_history", "args": {"student_id": "STU001"}},
]

# System thực thi:
for step in plan:
    result = call_tool(step["tool"], **step["args"])
```

### Tool Registry — "Menu nhà hàng"

Mỗi tool đăng ký vào 1 "menu" (registry):

```python
@register_tool(
    name="get_student_profile",
    description="Lấy thông tin học viên",
    risk_level="read_only",
)
def get_student_profile(student_id: str) -> dict:
    return STUDENTS.get(student_id)
```

Agent nhận menu → chọn món (tool) phù hợp với yêu cầu.

---

## 5. Permission — Ai Được Làm Gì?

4 roles, mỗi role có quyền khác nhau:

| Role | Xem student | Gửi tin phụ huynh | Approve actions | Xem báo cáo |
|------|------------|-------------------|-----------------|-------------|
| Support | ✓ (org mình) | ✗ | ✗ | ✗ |
| Mentor | ✓ (student mình) | ✗ | ✗ | ✗ |
| Manager | ✓ (team mình) | ✓ (sau approve) | ✓ | ✓ |
| Admin | ✓ (tất cả) | ✓ | ✓ | ✓ |

**Kiểm tra TRƯỚC khi lấy data, không phải sau.**

Tại sao? Nếu check sau → data đã bị đọc rồi (dù user không có quyền). Check trước = zero data exposure.

---

## 6. HITL — Human Approve/Reject

Khi agent đề xuất hành động nhạy cảm:

1. Agent: "Tôi muốn gửi tin nhắn cho phụ huynh student Nguyen An"
2. System: "Đây là sensitive action → dừng lại, chờ human"
3. UI hiện: proposed action + evidence + nút Approve/Reject
4. Human xem → Approve
5. Agent tiếp tục: gửi tin → xong

**Tại sao cần?**
- AI có thể sai → human catch mistakes
- Legal: gửi message cho phụ huynh cần authorization
- Trust: stakeholders tin hệ thống hơn khi có human oversight

---

## 7. Monitoring — Theo Dõi Sức Khỏe Hệ Thống

### Các metrics quan trọng

| Metric | Ý nghĩa | Ngưỡng cảnh báo |
|--------|---------|-----------------|
| Success rate | % requests thành công | < 95% → alert |
| p95 latency | 95% requests nhanh hơn giá trị này | > 2000ms → alert |
| Error rate | % requests lỗi | > 5% → alert |
| Tool accuracy | % tool calls thành công | < 90% → investigate |
| Approval rate | % actions được approve | — (tracking) |

### Circuit Breaker — "Cầu Dao Tự Ngắt"

Tình huống: Tool `get_student_profile` bị lỗi liên tục (DB down).

**Không có circuit breaker:**
- Request 1: gọi tool → chờ 30s timeout → fail
- Request 2: gọi tool → chờ 30s timeout → fail
- Request 3: gọi tool → chờ 30s timeout → fail
- User chờ 30s mỗi request → trải nghiệm TỆ

**Có circuit breaker:**
- Request 1: fail (count = 1)
- Request 2: fail (count = 2)  
- Request 3: fail (count = 3) → CIRCUIT OPEN
- Request 4: circuit open → trả fallback NGAY (<10ms)
- Request 5: circuit open → trả fallback NGAY
- 30s sau: thử 1 request (HALF_OPEN)
  - OK → CLOSED (bình thường lại)
  - Fail → OPEN tiếp

---

## 8. Webhook — "Chuông Cửa" Giữa Các Hệ Thống

### Outgoing: Platform → CRM

Khi agent update student status:
```
Platform → POST http://crm.company.com/webhook
Body: {"event": "student.status_changed", "student_id": "STU001", "new_status": "at_risk"}
```

CRM nhận → update record → trả "OK".

### Incoming: CRM → Platform

Khi CRM có event mới:
```
CRM → POST http://platform.com/api/webhooks/receive
Body: {"event": "lead.qualified", "lead_id": "LEAD001"}
```

Platform nhận → xử lý → trả "received".

**Webhook vs Polling:**
- Polling: gọi điện mỗi 5 phút hỏi "có tin gì mới không?" → tốn công, tốn tài nguyên
- Webhook: "có gì mới thì gọi cho tôi" → efficient, real-time

---

## 9. Chạy Project

### Local (không cần Docker)
```bash
# 1. Install dependencies
pip install -r requirements.txt

# 2. Run
python -m uvicorn app.main:app --reload

# 3. Mở browser
# http://localhost:8000 → Web UI
# http://localhost:8000/docs → Swagger API docs
```

### Docker
```bash
docker-compose up --build
# Mở http://localhost:8000
```

---

## 10. Cách Thêm Tool Mới (cho phỏng vấn)

Nếu tech lead hỏi "Nếu cần thêm 1 tool mới thì làm sao?"

1. Tạo file `app/tools/new_tool.py`
2. Viết function + decorator:
```python
@register_tool(name="new_tool", description="...", risk_level="read_only", required_permission="read")
def new_tool(param1: str) -> dict:
    return {"result": "..."}
```
3. Import trong `app/tools/__init__.py`
4. Xong! Tool tự động xuất hiện trong agent's tool list.

---

## 11. Cách Debug Khi Có Lỗi

1. Mở Swagger UI (`/docs`) → gọi POST `/api/run` trực tiếp
2. Xem response → field `events` → tìm step nào `status: "failed"`
3. Xem step đó: `input`, `output`, `error` → biết lỗi ở đâu
4. Xem structured log → search by `run_id`
5. Xem audit log → query SQLite: `SELECT * FROM audit_logs WHERE run_id = 'run_xxx'`

---

## 12. Checklist Tự Kiểm Tra Trước Phỏng Vấn

- [ ] Chạy project được (`python -m uvicorn app.main:app --reload`)
- [ ] Giải thích được 1 request đi từ frontend → backend → response
- [ ] Giải thích được LangGraph: state, node, edge, conditional edge
- [ ] Giải thích được tool calling: registry, execute, result
- [ ] Giải thích được HITL: tại sao cần, flow thế nào
- [ ] Giải thích được permission: 4 roles, check trước retrieval
- [ ] Giải thích được circuit breaker: 3 states, tại sao cần
- [ ] Giải thích được retry with exponential backoff
- [ ] Giải thích được webhook: outgoing vs incoming
- [ ] Giải thích được structured logging vs print
- [ ] Giải thích được p50/p95 latency
- [ ] Giải thích được audit log vs debug log
- [ ] Giải thích được Docker health check
- [ ] Giải thích được lead scoring formula
- [ ] Giải thích được churn risk detection
- [ ] Demo được 5 scenarios trên UI
- [ ] Biết cách thêm tool mới
- [ ] Biết cách debug khi có lỗi
