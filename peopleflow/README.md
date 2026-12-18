# PeopleFlow — Unified Employee Operations & Workflow Automation Platform

PeopleFlow is a full-stack employee operations and workflow orchestration platform connecting HR, IT, Admin, Finance, Payroll, and Learning & Development behind one natural-language employee experience.

**Core principle:** *One request, correct department, automated workflow, complete resolution.*

---

## Architecture & Tech Stack

- **Frontend:** Next.js 14 (App Router), React 18, TypeScript, Tailwind CSS, Lucide Icons, React Hook Form, Zod, Recharts
- **Backend:** Python 3.10+, FastAPI, Pydantic v2, SQLAlchemy 2.0, Alembic, SlowAPI, PyJWT, Bcrypt
- **Database:** PostgreSQL 16 + `pgvector` (via Docker Compose) with portable SQLite fallback for local development & automated testing
- **AI / RAG:** Configurable provider abstraction (`mock` deterministic classifier + feature-hash embeddings, `openai`, `openai_compatible`, `gemini`), structured JSON classification validated by backend business rules, PDF/DOCX/MD/TXT ingestion, and RAG strictly over approved/published policies
- **Security:** Bcrypt password hashing, JWT authentication, server-side RBAC across 8 roles, department-level ticket scoping, owner/payroll-only salary privacy, strict DSAR access control & mandatory human review, rate limiting, and immutable audit logs

---

## Project Structure

```text
peopleflow/
  frontend/        # Next.js App Router UI (app/, components/, hooks/, services/, types/, lib/)
  backend/         # FastAPI API, SQLAlchemy models, Alembic migrations, AI/RAG, workflows, tests
  database/        # PostgreSQL initialization SQL (pgvector extension)
  documents/       # Sample policy documents & uploaded policy/ticket files
  scripts/         # Database seed & developer utility scripts
  docker-compose.yml
  .env.example
```

---

## Demonstration Accounts (Synthetic Data)

All seeded accounts share the password: `Password123!`

| Role | Email | Name |
| --- | --- | --- |
| Employee | `employee@peopleflow.demo` | Aarav Sharma |
| Department Manager | `manager@peopleflow.demo` | Rohan Kulkarni |
| HR Administrator | `hradmin@peopleflow.demo` | Priya Nair |
| HR Manager | `hrmanager@peopleflow.demo` | Vikram Mehta |
| IT Support | `itsupport@peopleflow.demo` | Karthik Subramanian |
| Admin Staff | `admin@peopleflow.demo` | Meera Joshi |
| Finance / Payroll Staff | `finance@peopleflow.demo` | Siddharth Verma |
| Super Administrator | `superadmin@peopleflow.demo` | Ananya Rao |

---

## Setup & Running Locally

### Option 1: Docker Compose (PostgreSQL + pgvector + Backend + Frontend)

1. Copy `.env.example` to `.env` and set a strong `SECRET_KEY`.
2. Start the full stack:
   ```bash
   docker compose up --build
   ```
3. Open:
   - Frontend: `http://localhost:3000`
   - Backend Swagger API docs: `http://localhost:8000/docs`

### Option 2: Local Backend + Frontend Development

#### 1. Backend Setup
```powershell
cd peopleflow/backend
pip install -r requirements.txt
alembic upgrade head
uvicorn app.main:app --reload --port 8000
```
*Note:* By default, `DATABASE_URL` falls back to `sqlite:///./peopleflow.db` when PostgreSQL is not configured, and startup automatically seeds all roles, departments, demo accounts, workflows, policies, synthetic payroll records, and integrations. To use PostgreSQL, set `DATABASE_URL=postgresql+psycopg2://peopleflow:peopleflow_dev_password@localhost:5432/peopleflow` (or start `docker compose up -d postgres`).

#### 2. Frontend Setup
```powershell
cd peopleflow/frontend
npm install
npm run dev
```
Open `http://localhost:3000` and click any demo role on the login page.

---

## Running Automated Tests

The backend test suite includes **52 synthetic employee request classification accuracy tests** plus end-to-end integration tests for RBAC, manual reclassification, RAG draft policy isolation, multi-step reimbursement approvals, onboarding task permissions, payroll privacy, DSAR human-review enforcement, integration idempotency, analytics, and audit logs.

```powershell
cd peopleflow/backend
python -m pytest -v
```

---

## End-to-End Demonstration Scenarios

1. **Demo 1 — IT Request:** Sign in as `employee@peopleflow.demo` and submit `"I need a laptop for my new project."` -> AI routes to IT (`Hardware Request`), creates ticket & approval -> sign in as `manager@peopleflow.demo` to approve -> sign in as `itsupport@peopleflow.demo` to resolve.
2. **Demo 2 — Policy RAG Question:** Ask `"How many annual leaves can I take?"` on `/policies` -> retrieves approved `Annual & Sick Leave Policy`, cites version & section, and offers a direct `Apply for Leave` action.
3. **Demo 3 — Onboarding Automation:** Sign in as `hradmin@peopleflow.demo`, open `/onboarding`, and add a new hire -> automatically generates Pre-Onboarding, Day 1, and Day 2+ tasks assigned across HR, IT, Admin, Training, and Manager.
4. **Demo 4 — Multi-Step Approval:** Submit `"I want reimbursement for my client travel hotel bill and flight invoice."` -> routes to Manager (Step 1) -> then Finance/Payroll (Step 2) -> updates ticket & notifies requester.
5. **Demo 5 — DSAR Privacy Workflow:** Submit a DSAR on `/dsar` -> sign in as `hrmanager@peopleflow.demo` to verify identity, document redactions & mandatory human review, and securely close the request.

---

## External Integrations Note

Keka HRMS, Google Sheets, Google Apps Script, and SMTP email run in **clearly labeled Mock Adapter mode** unless real credentials are provided via `.env`. No synthetic integration is claimed as a live production connection without valid credentials.
