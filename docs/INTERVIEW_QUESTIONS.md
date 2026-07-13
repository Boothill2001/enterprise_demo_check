# 30 Câu Hỏi Phỏng Vấn + Câu Trả Lời Mẫu

> Dựa trên project AI Operations Automation Platform.
> Mỗi câu có: Câu hỏi → Cách trả lời → Code/JSON minh họa → Tips.

---

## PHẦN 1: AI AGENTS & LLM (Câu 1–8)

### Câu 1: "Giải thích AI Agent khác chatbot bình thường như thế nào?"

**Trả lời:**
Chatbot bình thường chỉ nhận câu hỏi → gọi LLM → trả lời text. Nó không có khả năng TỰ QUYẾT ĐỊNH làm gì.

AI Agent có 3 khả năng chatbot không có:
1. **Planning** — tự lên kế hoạch cần gọi tools nào
2. **Tool Calling** — tự gọi functions/APIs để lấy data thật
3. **Decision Making** — tự quyết định bước tiếp theo dựa trên kết quả

Trong project của tôi, agent nhận query "Check student progress" → tự classify intent → tự lên plan (gọi 4 tools) → tự execute → tự quyết định cần approval không → tự generate response.

**Code minh họa:** `app/agent/graph.py` — StateGraph với 10+ nodes, conditional edges.

---

### Câu 2: "Function Calling / Tool Calling hoạt động như thế nào?"

**Trả lời:**
Function calling = cơ chế để LLM output STRUCTURED JSON chỉ định function nào cần gọi + arguments gì. Hệ thống (không phải LLM) thực thi function đó rồi trả kết quả cho LLM.

Flow:
1. LLM nhận query + danh sách tools available (tool registry)
2. LLM output: `{"tool": "get_student_profile", "args": {"student_id": "STU001"}}`
3. System execute `get_student_profile(student_id="STU001")`
4. System trả kết quả cho LLM
5. LLM tiếp tục reasoning hoặc gọi tool khác

**Quan trọng:** LLM KHÔNG trực tiếp chạy code. Nó chỉ output JSON → system parse + execute.

**Code:** `app/tools/registry.py` — Tool registry pattern với decorator `@register_tool`.

---

### Câu 3: "Tool Registry pattern bạn thiết kế như thế nào?"

**Trả lời:**
Tôi dùng decorator pattern:

```python
@register_tool(
    name="get_student_profile",
    description="Lấy thông tin student",
    risk_level="read_only",
    required_permission="read_student"
)
def get_student_profile(student_id: str) -> dict:
    ...
```

Khi Python import module → decorator chạy → tool được đăng ký vào `TOOL_REGISTRY` dict.

Lợi ích:
- Thêm tool mới = viết 1 function + decorator (không sửa code khác)
- Mỗi tool có metadata: risk_level, permission, schema
- `get_tool_definitions()` export thành OpenAI function-calling format

---

### Câu 4: "LangGraph là gì? Tại sao dùng thay vì if-else chain?"

**Trả lời:**
LangGraph = framework xây dựng AI agent dưới dạng state machine (đồ thị có hướng).

Mỗi bước xử lý là 1 **node**. Kết nối giữa các bước là **edge**. Có **conditional edges** cho branching logic.

Tại sao KHÔNG dùng if-else:
1. **Observable** — mỗi node emit event → log được, monitor được
2. **Debuggable** — biết chính xác agent dừng ở node nào, input/output gì
3. **Resumable** — dừng ở node approval, resume sau khi human approve
4. **Testable** — test từng node riêng biệt

If-else chain: lẫn lộn logic, khó trace, không thể dừng giữa chừng.

**Code:** `app/agent/graph.py` — `StateGraph(AgentState)` với `add_node()`, `add_edge()`, `add_conditional_edges()`.

---

### Câu 5: "State trong LangGraph hoạt động thế nào?"

**Trả lời:**
State là 1 TypedDict chứa TẤT CẢ thông tin cần thiết cho 1 run.

Mỗi node:
1. Nhận state hiện tại
2. Xử lý (gọi tool, classify, etc.)
3. Return dict chỉ chứa fields CẦN UPDATE
4. LangGraph tự merge vào state

Ví dụ: Node `classify_intent` nhận state có `query`, return `{"intent": "investigation"}`. LangGraph merge → state giờ có cả `query` lẫn `intent`.

**Tại sao TypedDict?** → Type safety. IDE autocomplete. Developer biết state có fields gì.

---

### Câu 6: "Conditional edge trong graph hoạt động thế nào?"

**Trả lời:**
Conditional edge = "nếu điều kiện A thì đi node X, không thì đi node Y".

Ví dụ:
```python
def route_after_permission(state):
    if not state["permissions"]["allowed"]:
        return "generate_response"  # Permission denied → skip thẳng đến response
    return "classify_intent"        # OK → tiếp tục flow bình thường

graph.add_conditional_edges("check_permission", route_after_permission)
```

Trong project tôi có 2 conditional edges:
1. Sau permission check → denied thì kết thúc, allowed thì tiếp
2. Sau decision gate → cần approval thì đi wait_for_approval, không thì đi generate_response

---

### Câu 7: "Lead scoring agent bạn build hoạt động thế nào?"

**Trả lời:**
Agent nhận query "Score lead Tran B" → classify intent = `lead_scoring` → plan gọi 2 tools:
1. `get_lead_inquiry_data(lead_id)` — lấy data lead
2. `score_lead(lead_id)` — tính điểm

Scoring formula (weighted):
- Interest level (30%): high=10, medium=6, low=3
- Response time (20%): <1h=10, <4h=8, <24h=5, >24h=2
- Budget (20%): high=10, medium=6, low=3
- Education (15%): university=8, college=6, ...
- Source quality (15%): referral=10, website=7, ...

Output: `{"score": 82, "grade": "A", "reasoning": [...], "recommended_action": "Prioritize follow-up"}`

---

### Câu 8: "Churn risk detection bạn implement thế nào?"

**Trả lời:**
Tool `get_churn_risk(student_id)` tính churn score từ 4 signals:

- Days inactive (30%): >7 days = high risk
- Attendance rate (25%): <70% = risk
- Avg grade (20%): <6.0 = risk
- Payment status (25%): overdue = high risk

Score = weighted average, scale 0-1. >0.7 = HIGH risk.

Student Nguyen An: inactive 12 days + attendance 65% + grade 6.5 + payment overdue → churn score = 0.78 (HIGH).

---

## PHẦN 2: HITL & APPROVAL (Câu 9–12)

### Câu 9: "Human-in-the-Loop hoạt động thế nào trong system?"

**Trả lời:**
Flow:
1. Agent đề xuất action (ví dụ: gửi tin nhắn phụ huynh)
2. Decision gate check: risk_level == "high" → cần approval
3. Agent DỪNG tại node `wait_for_approval`
4. System tạo approval request → hiện trên Review Queue UI
5. Human xem evidence, proposed action → Approve hoặc Reject
6. Nếu Approve → agent tiếp tục execute action → generate response
7. Nếu Reject → agent ghi nhận → generate response nói "action rejected"

**Quan trọng:** Agent KHÔNG THỂ bypass approval. Không có edge đi thẳng từ decision_gate → execute_action.

---

### Câu 10: "Idempotency trong approval flow là gì?"

**Trả lời:**
Idempotency = "thực hiện N lần cho kết quả giống thực hiện 1 lần".

Trong approval: nếu user click Approve 2 lần (double-click) → chỉ approve 1 lần.

Implement: kiểm tra `status` trước khi update. Nếu đã `approved` rồi → return `already_processed`, không approve lại.

---

### Câu 11: "Tại sao action tools tách riêng khỏi read-only tools?"

**Trả lời:**
Risk classification:
- **Read-only** (get_student_profile, get_progress_history): tự do gọi, không thay đổi data
- **Sensitive** (send_parent_message, update_student_status): thay đổi data / tác động bên ngoài

Read-only tools: agent gọi thoải mái, không cần approval.
Sensitive tools: PHẢI qua decision gate → approval.

Tách riêng để: clear ownership, easy audit, impossible to accidentally skip approval.

---

### Câu 12: "Review queue bạn thiết kế thế nào?"

**Trả lời:**
- In-memory dict store (demo). Production: Redis hoặc PostgreSQL.
- Mỗi approval item có: query gốc, user info, proposed action, evidence, risk level, reason.
- Human reviewer thấy ĐẦY ĐỦ context trước khi quyết định.
- 3 options: Approve, Reject, Edit & Approve.
- Audit log ghi lại: ai approve, lúc nào, decision gì.

---

## PHẦN 3: MONITORING & RESILIENCE (Câu 13–18)

### Câu 13: "Structured logging khác print() thế nào?"

**Trả lời:**
`print("error!")` → Không biết: error ở đâu? lúc nào? ai gây ra? run_id nào?

Structured log:
```json
{"level": "error", "node": "execute_tools", "run_id": "run_123",
 "tool": "get_student_profile", "error": "timeout", "latency_ms": 5000,
 "timestamp": "2024-04-13T10:00:00Z"}
```

Lợi ích: filter by run_id, search by error type, alert khi error_rate > threshold.

---

### Câu 14: "p50 và p95 latency nghĩa là gì? Tại sao quan trọng?"

**Trả lời:**
- p50 (median): 50% requests nhanh hơn giá trị này
- p95: chỉ 5% requests chậm hơn giá trị này

Tại sao p95 thay vì average?
Average bị outlier ảnh hưởng. 99 requests = 100ms, 1 request = 10000ms → avg = 199ms (trông ổn).
Nhưng p95 = 100ms cho thấy hầu hết OK, p99 = 10000ms cho thấy có vấn đề.

**Production:** Alert khi p95 > threshold (ví dụ 2000ms).

---

### Câu 15: "Circuit breaker hoạt động thế nào?"

**Trả lời:**
3 states (giống cầu dao điện):

1. **CLOSED** (bình thường): request đi qua, đếm failures
2. Fail >= threshold (ví dụ 3 lần) → chuyển **OPEN**
3. **OPEN**: block TẤT CẢ requests, trả fallback response ngay (<10ms)
4. Sau timeout (ví dụ 30s) → chuyển **HALF_OPEN**
5. **HALF_OPEN**: thử 1 request
   - OK → CLOSED (service recovered)
   - Fail → OPEN (vẫn chết)

Tại sao cần? Tránh cascading failure. Service chết + không có CB → mỗi request chờ timeout 30s → toàn system chậm → user experience tệ.

---

### Câu 16: "Retry with exponential backoff nghĩa là gì?"

**Trả lời:**
Khi tool fail → retry, nhưng mỗi lần chờ LÂU HƠN:
- Attempt 1: chờ 1s
- Attempt 2: chờ 2s
- Attempt 3: chờ 4s

Tại sao không retry ngay? Server đang quá tải + retry ngay = thêm quá tải. Backoff cho server thời gian recover.

**Jitter:** thêm random delay nhỏ (ví dụ ±0.5s) để tránh "thundering herd" — nhiều clients retry cùng lúc.

---

### Câu 17: "Feedback loop trong AI system hoạt động thế nào?"

**Trả lời:**
1. AI trả lời → human reviewer kiểm tra
2. Nếu sai → human flag "incorrect" + comment lý do
3. System ghi lại feedback
4. Phân tích: "Agent hay sai khi trả lời về policy nào? Tool nào return data không chính xác?"
5. Cải thiện: update prompt, thêm validation, fix tool logic
6. Re-evaluate: chạy lại test cases → verify improvement
7. Deploy improved version

Đây là cách DUY NHẤT để cải thiện AI system sau deployment.

---

### Câu 18: "Audit log quan trọng thế nào?"

**Trả lời:**
Audit log ≠ debug log.

- **Debug log:** cho developers, tìm bug, có thể xóa
- **Audit log:** cho compliance/security, KHÔNG ĐƯỢC XÓA

Audit log ghi: WHO did WHAT, WHEN, with WHAT result.

Ví dụ: "user_001 (support) asked about STU001 at 2024-04-13 10:00. Agent called 4 tools. Manager approved action. Message sent to parent."

Use cases: incident investigation, compliance review, performance analysis.

---

## PHẦN 4: BACKEND & INTEGRATION (Câu 19–24)

### Câu 19: "Webhook hoạt động thế nào?"

**Trả lời:**
Webhook = "HTTP callback" — hệ thống A gửi POST request đến URL của hệ thống B khi có event.

2 loại trong project:
1. **Outgoing:** Agent complete action → fire webhook đến CRM để sync data
2. **Incoming:** CRM thông báo lead status changed → POST đến /api/webhooks/receive

Webhook vs Polling:
- Polling: B hỏi A "có gì mới không?" mỗi 5 giây (tốn resource)
- Webhook: A chủ động thông báo B khi có event (efficient)

---

### Câu 20: "Pydantic validation tại API layer tại sao quan trọng?"

**Trả lời:**
Fail fast principle.

Nếu validate ở API layer: user gửi `student_id = ""` → Pydantic trả 422 ngay → user biết lỗi → sửa → gửi lại. Mất 10ms.

Nếu KHÔNG validate: request đi vào agent → agent gọi tool → tool query DB → DB trả empty → agent confused → generate sai → user nhận được response sai. Mất 5000ms + waste compute.

---

### Câu 21: "CRM integration bạn implement thế nào?"

**Trả lời:**
Pattern: Event-driven integration via webhooks.

1. Agent update student status → gọi `sync_to_crm()`
2. `sync_to_crm()` gửi webhook POST đến CRM endpoint
3. CRM nhận → update record → trả ACK

Tại sao webhook thay vì direct DB write?
- Loosely coupled — CRM down ≠ platform down
- CRM thay đổi schema → chỉ sửa webhook handler, không sửa agent
- Audit trail — mỗi sync event được log

---

### Câu 22: "Tại sao dùng SQLite cho demo, production dùng gì?"

**Trả lời:**
SQLite cho demo:
- Zero setup (file-based)
- Đủ cho 1 instance
- Dễ inspect (sqlite3 CLI)

Production dùng PostgreSQL:
- Multi-instance support (concurrent writes)
- Better query performance at scale
- Backup/replication built-in
- JSON column support cho structured data

Migration path: chỉ cần thay database URL + connection logic. SQL queries giống nhau.

---

### Câu 23: "Health check endpoint dùng để làm gì?"

**Trả lời:**
Docker/K8s gọi `/api/health` mỗi 30 giây.

Nếu trả `{"status": "healthy"}` → OK.
Nếu fail 3 lần liên tục → container UNHEALTHY → orchestrator TỰ RESTART.

Production health check nên kiểm tra:
- Database connection OK?
- Critical dependencies reachable?
- Memory usage OK?
- Disk space OK?

→ Giữ uptime 99%+.

---

### Câu 24: "Docker multi-stage build là gì? Tại sao dùng?"

**Trả lời:**
2 stages:
1. **Builder:** install dependencies (pip install)
2. **Runtime:** copy installed packages + app code

Tại sao? Builder stage có build tools (gcc, headers...) nặng ~500MB.
Runtime stage chỉ có runtime dependencies → image nhỏ hơn ~60%.

Nhỏ hơn = deploy nhanh hơn, pull nhanh hơn, less attack surface.

---

## PHẦN 5: ARCHITECTURE & DESIGN (Câu 25–30)

### Câu 25: "Giải thích 1 request đi từ frontend đến response cuối cùng?"

**Trả lời:**
1. User nhập query trên UI → click "Run Agent"
2. Frontend POST JSON đến `/api/run`
3. FastAPI nhận → Pydantic validate request
4. Tạo run_id + trace_id
5. LangGraph StateGraph bắt đầu chạy:
   - check_permission → classify_intent → classify_risk
   - create_plan → execute_tools (gọi 3-4 tools)
   - aggregate_evidence → decision_gate
   - (nếu high risk) → wait_for_approval → execute_action
   - generate_response
6. Mỗi node emit StepEvent → frontend nhận qua response
7. Response cuối: final_answer + tất cả step events + metrics
8. Audit log ghi vào SQLite
9. Monitoring metrics update

---

### Câu 26: "System design trade-offs bạn đã chọn?"

**Trả lời:**
1. **In-memory store vs DB cho approvals:** Chọn in-memory (đơn giản, demo). Trade-off: mất data khi restart. Production: Redis/PostgreSQL.
2. **Mock LLM vs real API:** Mock by default (deterministic, free, fast). Trade-off: không test prompt engineering. Có toggle sang OpenAI.
3. **SQLite vs PostgreSQL:** SQLite (zero setup). Trade-off: single writer, no concurrent access. Production: PostgreSQL.
4. **Monolith vs microservices:** Monolith (1 FastAPI app). Trade-off: tighter coupling. OK cho team <5 devs. Scale: break into services later.

---

### Câu 27: "Làm sao scale system này lên production?"

**Trả lời:**
1. **Database:** SQLite → PostgreSQL (managed: AWS RDS)
2. **Approval store:** In-memory → Redis
3. **Deployment:** Docker → Kubernetes (auto-scaling)
4. **Monitoring:** In-app metrics → Prometheus + Grafana
5. **Logging:** Print → ELK stack (Elasticsearch + Logstash + Kibana)
6. **LLM:** Mock → OpenAI API with caching layer
7. **Webhooks:** Fire-and-forget → Queue (SQS/RabbitMQ) + retry
8. **CI/CD:** GitHub Actions → full pipeline with staging environment

---

### Câu 28: "Tại sao tách mỗi node thành 1 file riêng?"

**Trả lời:**
Single Responsibility Principle.

Mỗi file:
- 1 chức năng rõ ràng
- Dễ test riêng biệt
- Dễ đọc, dễ onboard developer mới
- Thay đổi 1 node không ảnh hưởng node khác

Nếu gom hết vào 1 file: khó test, khó debug, merge conflicts khi nhiều devs cùng sửa.

---

### Câu 29: "Error handling strategy tổng thể?"

**Trả lời:**
3 layers:
1. **Retry:** Transient errors (network glitch) → retry 3 lần với exponential backoff
2. **Circuit breaker:** Persistent errors → ngắt mạch, trả fallback
3. **Graceful degradation:** Partial failure → vẫn trả response với data có sẵn + warning

Principle: KHÔNG BAO GIỜ trả blank response. Luôn có fallback message cho user.

Mỗi error được: logged (structured), emitted (StepEvent), audited (SQLite).

---

### Câu 30: "Nếu bạn có thêm 1 tháng, bạn sẽ cải thiện gì?"

**Trả lời:**
1. **LLM-powered classification:** Thay keyword matching bằng LLM classifier (better accuracy)
2. **RAG for policy search:** Embed policies → vector DB → semantic search (thay vì keyword)
3. **Multi-agent:** Tách thành specialized agents (scoring agent, QA agent, ops agent)
4. **Real-time dashboard:** WebSocket + streaming charts (Grafana-style)
5. **A/B testing framework:** Test different prompts, measure quality metrics
6. **Evaluation pipeline:** Automated eval on test dataset → catch regressions
7. **Rate limiting + auth:** JWT authentication, per-user rate limits
8. **Caching layer:** Cache frequent tool results (Redis), reduce latency
