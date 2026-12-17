# UPI Spend Copilot

**An Agentic AI Financial Intelligence Platform for Personal UPI Expense Management**

UPI Spend Copilot transforms raw Indian UPI and bank statements into structured financial records, predictive budget intelligence, anomaly alerts, recurring payment tracking, what-if simulations, explainable health scores, and downloadable monthly PDF reports.

---

## Architecture Overview

- **Frontend**: React 19, TypeScript, Vite, Tailwind CSS v4, Recharts, Lucide Icons, React Router
- **Backend**: Python 3.11+, FastAPI, Pandas, Pydantic v2, ReportLab
- **Multi-Agent AI**: LangGraph (`StateGraph`) with 1 Central Orchestrator and 6 specialised agents:
  1. `Transaction Processing Agent` — CSV parsing, Indian date/INR normalisation, merchant extraction, duplicate detection
  2. `Categorisation Agent` — 15-category classifier with confidence scoring and user-correction memory
  3. `Financial Analysis Agent` — MoM trend analysis, category breakdowns, statistical anomaly checks
  4. `Budgeting Agent` — Budget utilisation, daily burn-rate projections, overrun warnings, goal alignment
  5. `Reminder Agent` — Recurring payment interval detection and predicted next bill dates
  6. `Reporting Agent` — Personalised recommendations and downloadable ReportLab PDF reports
- **LLM Providers**: Environment-driven **NVIDIA NIM** (primary) and **Groq** (optional alternative), plus a transparent deterministic Python/Pandas synthesis fallback when API keys are omitted.
- **Database & Auth**: **Supabase PostgreSQL + Supabase Auth + Storage + Row Level Security (RLS)** (`supabase/migrations/001_initial_schema.sql`), with a persistent local SQLite fallback for zero-credential local development.

---

## Project Folder Structure

```text
├── backend/
│   ├── app/
│   │   ├── agents/
│   │   │   ├── graph.py               # LangGraph orchestrator + 6 specialised agents
│   │   │   └── llm_client.py          # NVIDIA NIM & Groq client + deterministic fallback
│   │   ├── api/
│   │   │   └── routes.py              # REST API endpoints
│   │   ├── core/
│   │   │   ├── config.py              # Environment settings
│   │   │   └── security.py            # JWT auth, PBKDF2 hashing, rate limiter, safety checks
│   │   ├── db/
│   │   │   └── repository.py          # Dual-mode Supabase PostgreSQL / SQLite repository
│   │   ├── models/
│   │   │   └── schemas.py             # Pydantic v2 models & structured agent outputs
│   │   ├── services/
│   │   │   ├── anomaly_detector.py    # Explainable statistical anomaly detection
│   │   │   ├── budget_predictor.py    # Predictive EOM budget forecasting
│   │   │   ├── demo_data.py           # Isolated 4-month Indian UPI sample dataset
│   │   │   ├── financial_engine.py    # Deterministic Pandas/Python calculations & insights
│   │   │   ├── health_score.py        # Explainable 0–100 financial health score
│   │   │   ├── pdf_report.py          # ReportLab monthly PDF generator with charts
│   │   │   ├── recurring_detector.py  # Recurring bill/subscription pattern detector
│   │   │   ├── simulator.py           # Read-only What-If financial simulator
│   │   │   └── transaction_processor.py # Pandas CSV parser, mapper, duplicate flagger
│   │   └── main.py                    # FastAPI entrypoint
│   ├── tests/
│   │   └── test_api_and_engines.py    # End-to-end pytest suite
│   ├── .env.example
│   ├── pyproject.toml
│   └── requirements.txt
├── frontend/
│   ├── src/
│   │   ├── components/                # AppShell, DateFilterBar, StatCard, EmptyState
│   │   ├── context/AppContext.tsx     # Auth, workspace scope isolation, date filters
│   │   ├── lib/                       # API client & INR/date formatters
│   │   ├── pages/                     # All 14 application pages
│   │   ├── App.tsx
│   │   └── index.css
│   ├── .env.example
│   ├── package.json
│   └── vite.config.ts
├── supabase/
│   └── migrations/
│       └── 001_initial_schema.sql     # All 13 tables, indexes, triggers, RLS & Storage
├── demo/
│   └── sample_upi_statement.csv       # Ready-to-upload CSV test statement
└── README.md
```

---

## Local Setup Instructions

### 1. Backend Setup
```bash
cd backend
cp .env.example .env
uv venv .venv
uv pip install -r requirements.txt --python .venv/Scripts/python.exe
.venv/Scripts/python.exe -m uvicorn app.main:app --reload --port 8000
```

Run backend automated tests:
```bash
cd backend
.venv/Scripts/python.exe -m pytest -v
```

### 2. Frontend Setup
```bash
cd frontend
cp .env.example .env
npm install
npm run dev
```

Open `http://localhost:5173`.

---

## Environment Variables

### Backend (`backend/.env`)
| Variable | Purpose | Required |
|---|---|---|
| `SUPABASE_URL` | Supabase project URL | For Supabase mode (else SQLite fallback) |
| `SUPABASE_ANON_KEY` | Supabase anon key | For Supabase mode |
| `SUPABASE_SERVICE_ROLE_KEY` | Backend service role key (never exposed to frontend) | For Supabase mode |
| `SUPABASE_JWT_SECRET` | Supabase JWT secret for verifying user access tokens | Recommended for Supabase mode |
| `LLM_PROVIDER` | `auto`, `nvidia`, or `groq` | Optional (defaults to `auto`) |
| `NVIDIA_API_KEY` | NVIDIA NIM API key | Optional (deterministic fallback if unset) |
| `NVIDIA_MODEL` | e.g. `meta/llama-3.3-70b-instruct` | Optional |
| `GROQ_API_KEY` | Groq API key | Optional |
| `GROQ_MODEL` | e.g. `llama-3.3-70b-versatile` | Optional |
| `LOCAL_JWT_SECRET` | Signing secret for local auth mode | Required in local mode |
| `ALLOWED_ORIGINS` | Comma-separated frontend origins for CORS | Required in production |

### Frontend (`frontend/.env`)
| Variable | Purpose |
|---|---|
| `VITE_API_BASE_URL` | Deployed FastAPI backend URL (blank in local dev due to Vite proxy) |
| `VITE_SUPABASE_URL` | Optional Supabase URL |
| `VITE_SUPABASE_ANON_KEY` | Optional Supabase anon key |

---

## Database Setup (Supabase PostgreSQL)

1. Create a new Supabase project.
2. Open the **SQL Editor** and run `supabase/migrations/001_initial_schema.sql`.
3. This provisions all 13 tables (`profiles`, `transactions`, `categories`, `budgets`, `recurring_payments`, `alerts`, `financial_insights`, `agent_logs`, `user_preferences`, `financial_goals`, `monthly_summaries`, `chat_sessions`, `chat_messages`), foreign keys, indexes, auto-profile signup trigger, default categories, private storage buckets (`statements`, `reports`), and strict `auth.uid()` Row Level Security policies.
4. Set `SUPABASE_URL`, `SUPABASE_ANON_KEY`, `SUPABASE_SERVICE_ROLE_KEY`, and `SUPABASE_JWT_SECRET` in `backend/.env`.

---

## Key API Endpoints

- `GET /health` & `GET /api/system/status` — Health & active DB/LLM provider status
- `POST /api/auth/register`, `POST /api/auth/login`, `GET /api/auth/me` — Auth & profile
- `GET /api/dashboard` — KPIs, charts, budget utilization, and data-backed insights
- `GET/POST/PUT/DELETE /api/transactions` — Search, filter, manual CRUD, merchant memory learning
- `POST /api/transactions/csv/inspect`, `/preview`, `/commit` — 3-step Pandas CSV import with duplicate flags
- `GET/POST/DELETE /api/budgets` — Budgets & predictive end-of-month forecasts
- `GET /api/recurring`, `POST /api/recurring/scan`, `PATCH /api/recurring/{id}` — Recurring payment detection
- `GET /api/alerts`, `PATCH /api/alerts/{id}/read`, `POST /api/alerts/mark-all-read` — Anomaly & budget alerts
- `POST /api/simulator/what-if` — Read-only What-If financial impact simulator
- `GET /api/health-score` — Explainable 0–100 financial health score
- `GET /api/reports/monthly`, `GET /api/reports/monthly/pdf` — Monthly report & PDF download
- `POST /api/copilot/query`, `GET /api/copilot/sessions` — LangGraph multi-agent financial copilot
- `GET /api/agents/logs` — Genuine backend execution traces for Agent Activity Monitor

---

## Deployment Instructions

### Backend (Render / Railway / Fly.io)
- Root directory: `backend`
- Build command: `pip install -r requirements.txt`
- Start command: `uvicorn app.main:app --host 0.0.0.0 --port $PORT`
- Configure environment variables (`SUPABASE_*`, `NVIDIA_API_KEY` / `GROQ_API_KEY`, `ALLOWED_ORIGINS=https://your-netlify-site.netlify.app`).

### Frontend (Netlify)
- Base directory: `frontend`
- Build command: `npm run build`
- Publish directory: `frontend/dist`
- Add `VITE_API_BASE_URL=https://your-fastapi-backend.onrender.com` in Netlify environment variables and add a `_redirects` rule `/* /index.html 200` for SPA client routing.
