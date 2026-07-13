# AI Operations Automation Platform

> Production-style learning demo using mock data. Not a production deployment.

AI-powered operations automation platform for EdTech — demonstrates enterprise AI agent architecture with LangGraph orchestration, tool calling, human-in-the-loop approval, monitoring, and webhook integrations.

## Architecture

```
┌─────────────────────────────────────────────────────┐
│  Frontend (HTML + TailwindCSS + Alpine.js)          │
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
python -m uvicorn app.main:app --reload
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

## 5 Agent Intents

| Intent | Example Query | Tools Used |
|--------|--------------|------------|
| Investigation | "Check why student X has no update in 7 days" | student profile, progress history, churn risk, mentor workload |
| Lead Scoring | "Score lead Y from inquiry data" | lead inquiry data, score lead, CRM sync |
| Support QA | "Evaluate support quality for ticket Z" | support ticket, call transcript, QA scoring |
| Report Generation | "Generate weekly ops report" | weekly metrics, report generator |
| Action | "Send message to parent about progress" | student data + sensitive action (requires HITL approval) |

## Demo Scenarios

1. **Progress Tracking + Churn Risk** — `POST /api/run` with investigation query
2. **Lead Scoring** — Agent scores lead with weighted formula
3. **Support QA** — Agent evaluates ticket quality with rubric
4. **Automated Report** — Agent generates structured weekly report
5. **HITL Approval** — Sensitive action pauses for human review
6. **Permission Denied** — Mentor accessing unassigned student blocked
7. **Tool Timeout + Retry** — Simulated timeout with exponential backoff
8. **Circuit Breaker** — Multiple failures trigger circuit open + fallback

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

```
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
docs/
├── TUTORIAL_VI.md        # Vietnamese A-Z tutorial
└── INTERVIEW_QUESTIONS.md # 30 interview Q&A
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
