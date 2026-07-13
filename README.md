# AI Operations Automation Platform

> Production-style learning demo using mock data. Not a production deployment.

AI-powered operations automation platform for EdTech — demonstrates enterprise AI agent architecture with **LangGraph orchestration**, **tool calling**, **human-in-the-loop approval**, **monitoring**, and **webhook integrations**.

Built with: **FastAPI** | **LangGraph** | **Pydantic** | **SQLite** | **SSE** | **Glassmorphism UI**

---

## Screenshots

### Agent Playground — Ready State

Glassmorphism dark UI with animated empty state, 6 quick scenarios, and full configuration panel.

![Playground Ready](docs/screenshots/01_playground_ready.png)

---

### Scenario 1: Student Investigation (Progress Tracking + Churn Risk)

> *"Check why student Nguyen An has no update in 7 days and recommend actions"*

**Pipeline:** 12 steps including 4 tool calls — student profile, progress history, churn risk assessment, mentor workload check.

![Investigation Pipeline](docs/screenshots/02_investigation_pipeline.png)

**Rich Response** with structured sections, color-coded risk levels, bullet lists, and numbered recommendations:

![Investigation Response](docs/screenshots/03_investigation_response.png)

---

### Scenario 2: Lead Scoring

> *"Score lead Tran B from inquiry data and recommend follow-up"*

**Pipeline:** 10 steps — CRM data retrieval, lead scoring with weighted formula.

![Lead Scoring Pipeline](docs/screenshots/04_lead_scoring_pipeline.png)

**Response** with lead profile, scoring breakdown (82/100 Grade A), and priority recommendation:

![Lead Scoring Response](docs/screenshots/05_lead_scoring_response.png)

---

### Step Detail — Full I/O Inspection

Every pipeline step is expandable with syntax-highlighted JSON showing exact input/output:

![Step Detail JSON](docs/screenshots/06_step_detail_json.png)

---

### Scenario 3: Support QA (Customer Support Quality Assessment)

> *"Evaluate support quality for ticket T001"*

**Pipeline:** 11 steps — support ticket retrieval, call transcript analysis, QA scoring.

![Support QA Pipeline](docs/screenshots/07_support_qa_pipeline.png)

**Response** with ticket info, call quality score (7.5/10), and improvement feedback:

![Support QA Response](docs/screenshots/08_support_qa_response.png)

---

### Scenario 4: Automated Report Generation

> *"Generate weekly ops report for team Support"*

**Pipeline:** 10 steps — weekly metrics aggregation, report generation.

![Report Pipeline](docs/screenshots/09_report_pipeline.png)

**Response** with operations summary, highlights, and actionable insights:

![Report Response](docs/screenshots/10_report_response.png)

---

### Scenario 5: HITL Approval Flow (Sensitive Action)

> *"Send message to parent about student Nguyen An's progress"*

**Pipeline:** 13 steps — classified as `action` intent with `high` risk. Triggers **Human-in-the-Loop** approval before execution.

![HITL Action Pipeline](docs/screenshots/11_hitl_action_pipeline.png)

**Approval card** with Pending Approval badge, Reject/Approve buttons, and execution result after approval:

![HITL Approval Flow](docs/screenshots/12_hitl_approval_flow.png)

---

### Scenario 6: Permission Denied (RBAC)

Simulated permission denial — Support role attempting restricted action. Pipeline stops at Permission Check with `ACCESS DENIED` response.

![Permission Denied](docs/screenshots/13_permission_denied.png)

---

### Runs & Monitoring Dashboard

Real-time metrics: **14 total runs**, **85.7% success rate**, **96ms avg latency**, **1224ms P95**, **14.3% error rate**. Run history table with status badges.

![Monitoring Dashboard](docs/screenshots/14_monitoring_dashboard.png)

---

### Architecture Explorer

Interactive system diagram — click any component to learn what it does, why it exists, and how to debug it. 4 layers: Frontend, API (FastAPI), Agent (LangGraph), Tools, Infrastructure.

![Architecture Top](docs/screenshots/15_architecture_top.png)

![Architecture Bottom](docs/screenshots/16_architecture_bottom.png)

---

## Architecture

```text
┌─────────────────────────────────────────────────────┐
│  Frontend (HTML + CSS + JS — Glassmorphism Dark UI) │
│  4 pages: Playground, Review Queue, Runs, Arch      │
└───────────────┬─────────────────────────────────────┘
                │ REST + SSE
┌───────────────▼─────────────────────────────────────┐
│  FastAPI Backend                                     │
│  Pydantic Validation → Permission Check → LangGraph │
│                                                      │
│  LangGraph StateGraph (10 nodes):                    │
│  check_permission → classify_intent → classify_risk  │
│  → create_plan → execute_tools → aggregate_evidence  │
│  → decision_gate → [wait_approval] → generate_resp  │
│                                                      │
│  Tools: Student, Mentor, Lead Scoring, Support QA,   │
│         Reporting, CRM, Actions (13 mock tools)      │
│                                                      │
│  Infrastructure: Circuit Breaker, Retry, Fallback,   │
│  Audit Log (SQLite), Monitoring, Feedback Loop,      │
│  Webhooks (incoming + outgoing)                      │
└─────────────────────────────────────────────────────┘
```

## Quick Start

### Local (no Docker)

```bash
pip install -r requirements.txt

# Option 1: Easy launch (Windows)
start.bat

# Option 2: Manual
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
# Open http://localhost:8000
```

### Docker

```bash
docker-compose up --build
# Open http://localhost:8000
```

## Pages

| Page | URL | Description |
|------|-----|-------------|
| Agent Playground | `/` | Run queries, see real-time step execution |
| Review Queue | `/review` | Approve/reject AI-proposed actions |
| Runs & Audit | `/runs` | View past runs, metrics, audit logs |
| Architecture | `/architecture` | Interactive system diagram with explanations |
| Swagger API | `/docs` | Full API documentation |

## 5 Agent Intents (mapped to CV use cases)

| Intent | Example Query | Tools Used | CV Claim |
|--------|--------------|------------|----------|
| Investigation | "Check why student X has no update in 7 days" | student profile, progress history, churn risk, mentor workload | Progress tracking, Churn risk detection |
| Lead Scoring | "Score lead Y from inquiry data" | lead inquiry data, score lead, CRM sync | Lead scoring, CRM integration |
| Support QA | "Evaluate support quality for ticket Z" | support ticket, call transcript, QA scoring | Customer support QA, Call transcript analysis |
| Report Generation | "Generate weekly ops report" | weekly metrics, report generator | Automated report generation |
| Action | "Send message to parent about progress" | student data + sensitive action (requires HITL approval) | CRM integration, HITL approval |

## Demo Scenarios

1. **Progress Tracking + Churn Risk** — Agent calls 4 tools, detects 78% churn risk, recommends 3 actions
2. **Lead Scoring** — Agent scores lead 82/100 (Grade A), recommends high-priority follow-up within 24h
3. **Support QA** — Agent evaluates ticket quality 7.5/10, identifies improvement areas
4. **Automated Report** — Agent generates structured weekly ops report with highlights + metrics
5. **HITL Approval** — Sensitive action pauses for human review, executes after approval
6. **Permission Denied** — Role-based access control blocks unauthorized actions
7. **Tool Timeout + Retry** — Simulated timeout with exponential backoff recovery
8. **Circuit Breaker** — Multiple failures trigger circuit open + fallback response

## Technical Decisions

| Decision | Rationale |
|----------|-----------|
| LangGraph over LangChain Agent | Predictable flow, auditable, supports interrupt/resume |
| Mock LLM by default | Deterministic, no API key, fast, testable |
| HTML+JS over Next.js | Single deployment (FastAPI serves everything), simpler |
| SQLite over PostgreSQL | Zero setup for demo. Same SQL, easy migration |
| In-memory approval store | Simple for demo. Production: Redis/PostgreSQL |
| Keyword intent classification | Deterministic for demo. Production: LLM classifier |

## Project Structure

```text
app/
├── main.py              # FastAPI entry point
├── config.py             # Environment config
├── schemas/              # Pydantic request/response models
├── api/routes.py         # All API endpoints
├── agent/
│   ├── state.py          # AgentState TypedDict
│   ├── graph.py          # LangGraph StateGraph
│   └── nodes/            # 10 node functions (1 file each)
├── tools/                # 13 mock tools with registry
├── permissions/          # RBAC role-based access control
├── hitl/                 # Human-in-the-loop approval
├── monitoring/           # Structured logging + metrics
├── resilience/           # Retry, circuit breaker, fallback
├── webhooks/             # Incoming + outgoing webhooks
└── audit/                # SQLite audit logging
frontend/templates/       # 4 HTML pages (Jinja2)
tests/                    # 42 tests (pytest)
docs/
├── screenshots/          # UI demo screenshots
├── TUTORIAL_VI.md        # Vietnamese A-Z tutorial
└── INTERVIEW_QUESTIONS.md # 30 interview Q&A
```

## Tests

```bash
pytest tests/ -v
# 42 tests: schemas, permissions, tools, resilience, approval, webhooks
```

## Interview Talking Points

- **1 request lifecycle**: Frontend → Pydantic → LangGraph (10 nodes) → Response
- **Tool calling**: Registry pattern, 13 tools, read-only vs sensitive classification
- **HITL**: Decision gate → approval queue → human approve/reject → resume
- **Monitoring**: Structured JSON logging, p50/p95 latency, success/error rates
- **Resilience**: Circuit breaker (3 states), exponential backoff retry, fallback responses
- **Webhooks**: Outgoing (CRM sync) + incoming (event notification)
- **Permissions**: 4 roles (support/mentor/manager/admin), pre-retrieval check

## License

MIT — Educational demo project.
