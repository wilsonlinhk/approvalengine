# Internal Approval Engine (IAE)

A reusable, multi-type approval workflow engine. MVP supports **Cost Estimates** and **Purchase Requests**, with a generic framework for adding Leave Applications, Invoices, and more.

## Architecture

```
approvalengine/
├── backend/          # FastAPI + SQLAlchemy 2.0 (async)
│   ├── app/
│   │   ├── models/           # SQLAlchemy models
│   │   ├── schemas/          # Pydantic DTOs
│   │   ├── routers/          # API endpoints
│   │   ├── services/         # ApprovalEngineService (core)
│   │   └── utils/            # Notifications, APScheduler
│   └── alembic/              # Database migrations
└── frontend/         # React 18 + Vite + TanStack Query + Tailwind
```

## Quick Start (Local)

### Backend

```bash
cd backend
python -m venv .venv
.venv\Scripts\activate        # Windows
pip install -r requirements.txt
copy .env.example .env
alembic upgrade head
python -m app.seed
uvicorn app.main:app --reload --port 8000
```

API docs: http://localhost:8000/docs

### Frontend

```bash
cd frontend
npm install
npm run dev
```

UI: http://localhost:5173

## Key API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/cost-estimates` | Create draft estimate |
| POST | `/api/purchase-requests` | Create draft purchase request |
| POST | `/api/documents/{entity_type}/{id}/submit` | Submit for approval |
| GET | `/api/my-pending-approvals` | Approver inbox |
| POST | `/api/approvals/{id}/stages/{order}/approve` | Approve stage |
| POST | `/api/approvals/{id}/stages/{order}/reject` | Reject → initiator |
| GET | `/api/admin/workflows` | List workflows (admin) |
| GET | `/api/notifications` | In-app notifications |

## Auth (MVP Dev Mode)

Set `AUTH_ENABLED=false` (default). Pass a Bearer token:

```
Authorization: Bearer <user_id>:<role1,role2>
```

Example: `Bearer manager-1:manager` for approver testing.

Switch users in the UI header dropdown.

## Workflow Rules

On submit, the engine evaluates rules by:

1. `entity_type` match
2. `department_id`, `cost_type` (if specified)
3. `min_amount` / `max_amount` range
4. Highest `priority` wins

Seeded workflows:

**Cost Estimates**
- **Standard** (≤ $50,000): Manager → Finance
- **High Value** (> $50,000): Manager → Finance → Director

**Purchase Requests**
- **Standard** (≤ $10,000): Manager → Procurement
- **High Value** (> $10,000): Manager → Procurement → Finance
- **Urgent**: Procurement (fast-track)

## Azure SQL (Production)

```env
DATABASE_URL=mssql+aioodbc://user:pass@server.database.windows.net/iae?driver=ODBC+Driver+18+for+SQL+Server&Encrypt=yes
AUTH_ENABLED=true
AZURE_TENANT_ID=...
AZURE_CLIENT_ID=...
```

## Tests

```bash
cd backend
pytest tests/ -v
```

## Implementation Status

| Phase | Status |
|-------|--------|
| 1. DB models + Alembic | Done |
| 2. ApprovalEngineService + APIs | Done |
| 3. Cost Estimate CRUD + submit | Done |
| 4. Approval decisions + notifications | Done |
| 5. Scheduler (reminders/escalation) | Done |
| 6. React UI | Done |
| 7. Azure AD auth (production) | Stub ready |
