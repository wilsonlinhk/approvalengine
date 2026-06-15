# Internal Approval Engine (IAE) — Developer Guide

This document is for developers onboarding to the **approvalengine** project. It explains the architecture, API endpoints, database schema, workflow configuration, and how to verify that approvals are working correctly.

**Repository:** https://github.com/wilsonlinhk/approvalengine

---

## Table of Contents

1. [Overview](#1-overview)
2. [Architecture](#2-architecture)
3. [Local Setup](#3-local-setup)
4. [Authentication (Dev Mode)](#4-authentication-dev-mode)
5. [End-to-End Approval Flow](#5-end-to-end-approval-flow)
6. [API Reference](#6-api-reference)
7. [Database Schema](#7-database-schema)
8. [Workflow Configuration](#8-workflow-configuration)
9. [Role-Based Assignee Escalation](#9-role-based-assignee-escalation)
10. [Verifying Workflows Work Correctly](#10-verifying-workflows-work-correctly)
11. [Key Source Files](#11-key-source-files)
12. [Extending the Engine](#12-extending-the-engine)

---

## 1. Overview

The Internal Approval Engine (IAE) is a **generic, multi-type approval workflow system**. It separates:

| Layer | Purpose |
|-------|---------|
| **Business documents** | Cost estimates, purchase requests (extensible to more types) |
| **Workflow templates** | Reusable approval paths configured by admins |
| **Approval runtime** | Per-submission instances, stage records, notifications, audit log |

**Currently supported document types (`entity_type`):**

| `entity_type` | Description |
|---------------|-------------|
| `cost_estimate` | CapEx/OpEx cost estimates with line items |
| `purchase_request` | Purchase requests with vendor, urgency, line items |

**Tech stack:**

| Component | Technology |
|-----------|------------|
| Backend | FastAPI, SQLAlchemy 2.0 (async), Alembic, APScheduler |
| Frontend | React 18, Vite, TanStack Query, Tailwind CSS |
| Local DB | SQLite (`backend/iae.db`) |
| Production DB | Azure SQL (via connection string) |

---

## 2. Architecture

```
approvalengine/
├── backend/
│   ├── app/
│   │   ├── models/           # SQLAlchemy ORM models
│   │   ├── schemas/          # Pydantic request/response DTOs
│   │   ├── routers/          # FastAPI route handlers
│   │   ├── services/         # Business logic (ApprovalEngineService, etc.)
│   │   └── utils/            # Notifications, scheduler
│   └── alembic/              # Database migrations
└── frontend/
    └── src/
        ├── pages/            # UI screens
        ├── services/api.ts   # Axios API client
        └── stores/           # Auth state (Zustand)
```

### Data flow (high level)

```mermaid
flowchart TB
  subgraph config [Configuration - seeded / admin]
    AW[approval_workflows]
    AWS[approval_workflow_stages]
    AWR[approval_workflow_rules]
    ARM[approval_role_members]
  end

  subgraph docs [Documents - created by users]
    CE[cost_estimates]
    PR[purchase_requests]
  end

  subgraph runtime [Runtime - created on submit]
    AI[approval_instances]
    AR[approval_records]
    SN[approval_workflow_snapshots]
    AL[approval_audit_log]
    N[notifications]
  end

  User -->|Save Draft| docs
  User -->|Submit| runtime
  config -->|workflow selection| runtime
  ARM -->|role → user chain| AR
```

### Core service

All approval logic lives in **`ApprovalEngineService`** (`backend/app/services/approval_engine.py`):

- `determine_workflow()` — picks which workflow template applies
- `submit_for_approval()` — starts an approval instance
- `process_decision()` — approve or reject a stage
- `get_my_pending_approvals()` — approver inbox

Role resolution and escalation live in **`role_assignee.py`**.

---

## 3. Local Setup

### Backend

```powershell
cd backend
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
alembic upgrade head
python -m app.seed
uvicorn app.main:app --reload --port 8000
```

- API docs (Swagger): http://localhost:8000/docs
- Health check: http://localhost:8000/health

### Frontend

```powershell
cd frontend
npm install
npm run dev
```

- UI: http://localhost:5173
- Vite proxies `/api` → `http://localhost:8000`

### Database file

Local SQLite database: `backend/iae.db`

Inspect with Beekeeper Studio, DB Browser for SQLite, or Python:

```python
import sqlite3
conn = sqlite3.connect("iae.db")
```

---

## 4. Authentication (Dev Mode)

Set `AUTH_ENABLED=false` in `backend/.env` (default).

Pass a Bearer token on every API request:

```
Authorization: Bearer <user_id>:<role1,role2>
```

**Examples:**

| Token | Meaning |
|-------|---------|
| `Bearer demo-user` | User `demo-user`, role `employee` only |
| `Bearer manager-1:manager` | User `manager-1` with `manager` role |
| `Bearer finance-1:finance` | User `finance-1` with `finance` role |
| `Bearer admin-1:admin` | Admin user (required for `/api/admin/*`) |

If no token is sent, the API defaults to `demo-user` with roles `employee, admin`.

The frontend user switcher (header dropdown) sets the token via `authStore.ts`.

**Production:** `AUTH_ENABLED=true` with Azure AD JWT validation (stub in `app/core/auth.py`).

---

## 5. End-to-End Approval Flow

### Step 1 — Create document (draft)

User creates a cost estimate or purchase request. Status = `draft`.

- **API:** `POST /api/cost-estimates` or `POST /api/purchase-requests`
- **DB:** Row in `cost_estimates` / `purchase_requests` + line items
- **No approval records created yet**

### Step 2 — Submit for approval

User clicks **Submit for Approval**.

- **API:** `POST /api/documents/{entity_type}/{entity_id}/submit`
- **Engine:**
  1. Validates document is `draft` or `rejected`
  2. Calls `determine_workflow()` to select a workflow template
  3. Creates `approval_instances` row
  4. Creates `approval_records` for each stage (first = `pending`, rest = `skipped`)
  5. Resolves each stage's approver(s) from role or user ID
  6. Notifies **first priority assignee** only
  7. Saves document snapshot in `approval_workflow_snapshots`
  8. Sets document status → `submitted`

### Step 3 — Approve or reject

Current assignee acts on the active stage.

- **Approve:** `POST /api/approvals/{instance_id}/stages/{stage_order}/approve`
- **Reject:** `POST /api/approvals/{instance_id}/stages/{stage_order}/reject`

On **approve:** next stage activates, first assignee of that stage is notified.  
On **reject:** instance completes as `rejected`, document returns to `rejected` (initiator can edit and resubmit).

### Step 4 — Completion

When all stages are approved:

- `approval_instances.status` → `approved`
- Document status → `approved`
- Initiator receives notification

### Document status values

| Status | Meaning |
|--------|---------|
| `draft` | Editable, not submitted |
| `submitted` | Submitted, first stage pending |
| `in_review` | Mid-workflow (stage 2+) |
| `approved` | Fully approved |
| `rejected` | Rejected; initiator can edit and resubmit |

---

## 6. API Reference

Base URL: `http://localhost:8000` (local)

All endpoints require `Authorization` header unless noted.

### Health

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/health` | Service health check |

---

### Cost Estimates

Prefix: `/api/cost-estimates`

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/cost-estimates` | Create draft estimate |
| GET | `/api/cost-estimates` | List estimates (`?mine=true`, `?status=draft`) |
| GET | `/api/cost-estimates/{id}` | Get single estimate with line items |
| PUT | `/api/cost-estimates/{id}` | Update draft/rejected estimate |
| DELETE | `/api/cost-estimates/{id}` | Delete draft only |

**Create body example:**

```json
{
  "title": "Office Renovation",
  "description": "Q2 project",
  "department_id": "ENG",
  "cost_type": "capex",
  "line_items": [
    { "description": "Paint", "quantity": "10", "unit_price": "50" }
  ]
}
```

---

### Purchase Requests

Prefix: `/api/purchase-requests`

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/purchase-requests` | Create draft purchase request |
| GET | `/api/purchase-requests` | List (`?mine=true`, `?status=`) |
| GET | `/api/purchase-requests/{id}` | Get with line items |
| PUT | `/api/purchase-requests/{id}` | Update draft/rejected |
| DELETE | `/api/purchase-requests/{id}` | Delete draft only |

---

### Approvals

Prefix: `/api`

| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | `/api/documents/{entity_type}/{entity_id}/submit` | Submit document for approval |
| GET | `/api/my-pending-approvals` | Current user's approver inbox |
| POST | `/api/approvals/{instance_id}/stages/{order}/approve` | Approve active stage |
| POST | `/api/approvals/{instance_id}/stages/{order}/reject` | Reject active stage |
| GET | `/api/documents/{entity_type}/{entity_id}/approval-history` | All approval instances for a document |
| GET | `/api/approvals/{instance_id}` | Get approval instance with records |

**Decision body (approve/reject):**

```json
{ "comment": "Looks good" }
```

**`entity_type` values:** `cost_estimate`, `purchase_request`

---

### Notifications

Prefix: `/api/notifications`

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/notifications` | List notifications for current user (`?unread_only=true`) |
| GET | `/api/notifications/unread-count` | Unread count |
| POST | `/api/notifications/{id}/read` | Mark one as read |
| POST | `/api/notifications/read-all` | Mark all as read |

---

### Admin (requires `admin` role)

Prefix: `/api/admin`

#### Workflows

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/admin/workflows` | List all workflows with stages and rules |
| POST | `/api/admin/workflows` | Create workflow with stages and rules |
| GET | `/api/admin/workflows/{id}` | Get one workflow |
| PATCH | `/api/admin/workflows/{id}` | Update name, description, priority, is_active |
| DELETE | `/api/admin/workflows/{id}` | Deactivate workflow (soft delete) |
| POST | `/api/admin/workflows/{id}/stages` | Add a stage |
| POST | `/api/admin/workflows/{id}/rules` | Add a routing rule |

#### Role members

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/api/admin/role-members` | List role members (`?role=manager`) |
| POST | `/api/admin/role-members` | Add user to a role with priority |

**Create role member body:**

```json
{
  "role": "manager",
  "user_id": "manager-3",
  "email": "manager3@company.com",
  "priority": 3,
  "department_id": "ENG"
}
```

---

## 7. Database Schema

### 7.1 Workflow configuration tables

These are **templates** — configured once (seed or admin), reused for every submission.

#### `approval_workflows`

| Column | Type | Purpose |
|--------|------|---------|
| `id` | int | Primary key |
| `name` | string | Display name |
| `entity_type` | string | `cost_estimate`, `purchase_request`, etc. |
| `description` | text | Optional description |
| `is_active` | bool | Inactive workflows are ignored |
| `priority` | int | Tie-breaker when multiple workflows match |

#### `approval_workflow_stages`

Defines **ordered approval steps** for a workflow.

| Column | Type | Purpose |
|--------|------|---------|
| `workflow_id` | FK | Parent workflow |
| `stage_order` | int | 1, 2, 3… execution order |
| `name` | string | e.g. "Department Manager" |
| `approver_role` | string | Role name (e.g. `manager`) — resolved via `approval_role_members` |
| `approver_user_id` | string | Specific user ID (bypasses role) |
| `timeout_hours` | int | Hours before escalating to next assignee in role chain |

**Note:** Set either `approver_role` OR `approver_user_id`, not both.

#### `approval_workflow_rules`

Determines **which workflow** applies when a document is submitted.

| Column | Type | Purpose |
|--------|------|---------|
| `workflow_id` | FK | Workflow to use if rule matches |
| `entity_type` | string | Document type filter |
| `min_amount` | decimal | Minimum `total_amount` (inclusive) |
| `max_amount` | decimal | Maximum `total_amount` (inclusive) |
| `department_id` | string | Optional department filter |
| `cost_type` | string | For estimates: `capex`/`opex`; for PRs: matches `urgency` or `purchase_category` |
| `priority` | int | Higher priority rules win |
| `is_active` | bool | Inactive rules ignored |

**Workflow selection algorithm** (`determine_workflow`):

1. Load all active rules for the `entity_type`
2. Filter by `department_id`, `cost_type`/urgency, amount range
3. Score matching rules (priority + specificity bonuses)
4. Return highest-scoring workflow
5. Fallback: highest-priority active workflow for entity type

#### `approval_role_members`

Maps **roles to real users** with priority order for escalation.

| Column | Type | Purpose |
|--------|------|---------|
| `role` | string | e.g. `manager`, `finance` |
| `user_id` | string | User identifier (matches auth token) |
| `email` | string | For email notifications |
| `priority` | int | 1 = first notified, 2 = second on timeout, etc. |
| `department_id` | string | Optional; if set, only applies to that department |
| `is_active` | bool | Inactive members skipped |

---

### 7.2 Business document tables

#### `cost_estimates` / `cost_estimate_line_items`

| Key fields | Purpose |
|------------|---------|
| `title`, `description` | Document content |
| `total_amount` | Sum of line items; used for workflow rule matching |
| `department_id` | Department code (ENG, FIN, etc.) |
| `cost_type` | `capex` or `opex` |
| `status` | `draft`, `submitted`, `in_review`, `approved`, `rejected` |
| `version` | Incremented on resubmit after rejection |
| `initiator_id` | User who created the document |
| `submitted_at` | When last submitted |
| `rejection_comment` | Set when rejected |

#### `purchase_requests` / `purchase_request_line_items`

Similar to cost estimates, plus:

| Key fields | Purpose |
|------------|---------|
| `vendor_name` | Vendor |
| `purchase_category` | Category |
| `urgency` | `standard`, `urgent`, etc. — used in rule matching |
| `justification` | Required text |
| `needed_by_date` | Optional date |

---

### 7.3 Approval runtime tables

Created when a document is **submitted**.

#### `approval_instances`

One row per submission (resubmit after rejection creates a new instance with higher `version`).

| Column | Purpose |
|--------|---------|
| `entity_type`, `entity_id` | Links to document |
| `workflow_id` | Which template was used |
| `version` | Document version at submit time |
| `status` | `pending`, `approved`, `rejected`, `cancelled` |
| `current_stage_order` | Active stage number |
| `submitted_by` | Initiator user ID |

#### `approval_records`

One row per **stage** within an instance.

| Column | Purpose |
|--------|---------|
| `instance_id` | Parent instance |
| `stage_order`, `stage_name` | Which stage |
| `assigned_approver_id` | **Current** active assignee user ID |
| `status` | `pending`, `approved`, `rejected`, `skipped` |
| `decided_by`, `decided_at`, `decision_comment` | Decision audit |
| `assignee_chain_json` | JSON array of ordered assignees for this stage |
| `current_assignee_index` | Index into chain (0 = first priority) |
| `current_notified_at` | When current assignee was last notified |
| `stage_timeout_hours` | Copied from workflow stage; escalation timer |
| `reminder_sent_at` | Reminder sent to current assignee |
| `escalated_at` | Set when all assignees exhausted → admin notified |

**`assignee_chain_json` example:**

```json
[
  {"user_id": "manager-1", "email": "manager-1@dev.local", "priority": 1},
  {"user_id": "manager-2", "email": "manager-2@dev.local", "priority": 2}
]
```

#### `approval_workflow_snapshots`

Frozen JSON copy of the document at submit time (for audit/comparison).

#### `approval_audit_log`

| Column | Purpose |
|--------|---------|
| `action` | `submitted`, `approved`, `rejected`, `assignee_escalated`, `admin_escalated` |
| `actor_id` | User or `system` |
| `details_json` | Extra context |

#### `notifications`

In-app notifications per `user_id`. Created on submit, stage advance, approve, reject, reminder, escalation.

---

## 8. Workflow Configuration

### 8.1 Seeded workflows (default)

Run `python -m app.seed` to populate defaults.

**Cost Estimates:**

| Workflow | Condition | Stages |
|----------|-----------|--------|
| Standard | amount ≤ $50,000 | Manager → Finance |
| High Value | amount > $50,000 | Manager → Finance → Director |

**Purchase Requests:**

| Workflow | Condition | Stages |
|----------|-----------|--------|
| Standard | amount ≤ $10,000 | Manager → Procurement |
| High Value | amount > $10,000 | Manager → Procurement → Finance |
| Urgent | urgency = urgent | Procurement (fast-track) |

**Seeded role members:**

| Role | Users (priority order) |
|------|------------------------|
| manager | manager-1 (1), manager-2 (2) |
| finance | finance-1 (1), finance-2 (2) |
| procurement | procurement-1 (1), procurement-2 (2) |
| director | director-1 (1) |

### 8.2 Creating a new workflow via API

Use an admin token: `Authorization: Bearer demo-user` (default has admin role).

```http
POST /api/admin/workflows
Content-Type: application/json

{
  "name": "Large CapEx Approval",
  "entity_type": "cost_estimate",
  "description": "Extra review for large CapEx",
  "priority": 15,
  "stages": [
    {
      "stage_order": 1,
      "name": "Department Manager",
      "approver_role": "manager",
      "timeout_hours": 48
    },
    {
      "stage_order": 2,
      "name": "Finance Review",
      "approver_role": "finance",
      "timeout_hours": 48
    }
  ],
  "rules": [
    {
      "entity_type": "cost_estimate",
      "min_amount": 25000,
      "max_amount": 75000,
      "cost_type": "capex",
      "priority": 15
    }
  ]
}
```

### 8.3 Configuration checklist

Before a workflow can run end-to-end:

1. **Workflow** exists and `is_active = true`
2. **Stages** defined with `stage_order` 1, 2, 3…
3. Each stage has `approver_role` or `approver_user_id`
4. **Rule** links workflow to matching documents (entity type, amount, department, etc.)
5. **Role members** exist for every `approver_role` used (via seed or `POST /api/admin/role-members`)
6. For email: set `EMAIL_ENABLED=true` and SMTP settings in `.env`

### 8.4 Assigning users to roles

```http
POST /api/admin/role-members

{
  "role": "manager",
  "user_id": "manager-3",
  "email": "wilson@company.com",
  "priority": 1,
  "department_id": "ENG"
}
```

- **Lower `priority` number = notified first**
- Optional `department_id` scopes the user to documents from that department only
- If no department-scoped members match, global members (no `department_id`) are used

---

## 9. Role-Based Assignee Escalation

When a stage uses `approver_role`, the engine:

1. Resolves role → ordered list from `approval_role_members`
2. Sets `assigned_approver_id` to **priority 1** user only
3. Notifies that user (in-app + email if configured)
4. Only that user sees the item in **Pending Approvals**

### Escalation (background scheduler)

Runs every hour via APScheduler (`app/utils/scheduler.py`).

| Timer | Source | Action |
|-------|--------|--------|
| Reminder | `REMINDER_HOURS` (default 48) | Remind current assignee |
| Escalation | `stage.timeout_hours` (fallback: `ESCALATION_HOURS` = 72) | Notify next priority user |
| Final | All assignees notified, no action | Notify `admin`, log `admin_escalated` |

On escalation:

- `current_assignee_index` increments
- `assigned_approver_id` updates to next user
- `current_notified_at` resets
- Audit log entry: `assignee_escalated`

**Important:** If any assignee approves or rejects, the stage ends — remaining users in the chain are **not** notified.

### Stages with `approver_user_id`

Single fixed user; no chain or escalation within the stage.

---

## 10. Verifying Workflows Work Correctly

### 10.1 Manual UI test

1. Start backend + frontend
2. Switch user to **employee** (initiator) in header dropdown
3. Create a cost estimate, save draft
4. Submit for approval
5. Switch to **manager-1** (`manager` role) — should see item in **Pending Approvals**
6. Approve
7. Switch to **finance-1** — should see next stage
8. Approve — document status should be **approved**

### 10.2 API test (curl / Swagger)

```http
# 1. Create estimate
POST /api/cost-estimates
Authorization: Bearer initiator-1

# 2. Submit
POST /api/documents/cost_estimate/1/submit
Authorization: Bearer initiator-1

# 3. Check pending (as manager-1)
GET /api/my-pending-approvals
Authorization: Bearer manager-1:manager

# 4. Approve stage 1
POST /api/approvals/1/stages/1/approve
Authorization: Bearer manager-1:manager
Content-Type: application/json
{"comment": "OK"}

# 5. Verify document status
GET /api/cost-estimates/1
```

### 10.3 Automated tests

```powershell
cd backend
pytest tests/ -v
```

Key tests in `tests/test_approval_engine.py`:

| Test | Verifies |
|------|----------|
| `test_create_and_submit_estimate` | Draft + submit creates instance |
| `test_approve_flow` | Single-stage approve completes document |
| `test_purchase_request_flow` | Purchase request path |
| `test_role_assignee_first_priority_only` | Only priority-1 manager sees pending |
| `test_role_assignee_escalation` | Timeout escalates to priority-2 |

### 10.4 SQL verification (Beekeeper / SQLite)

```sql
-- Workflow templates loaded?
SELECT id, name, entity_type, priority FROM approval_workflows;

-- Role members configured?
SELECT role, user_id, priority, email FROM approval_role_members ORDER BY role, priority;

-- Document submitted?
SELECT id, title, status, total_amount, initiator_id FROM cost_estimates ORDER BY id DESC;

-- Approval instance running?
SELECT id, entity_type, entity_id, status, current_stage_order, submitted_by
FROM approval_instances ORDER BY id DESC;

-- Who must act now?
SELECT instance_id, stage_order, stage_name, assigned_approver_id,
       current_assignee_index, status, current_notified_at
FROM approval_records WHERE status = 'pending';

-- Full picture for estimate ID 1
SELECT ce.title, ce.status, ai.status AS approval_status, ar.stage_order,
       ar.stage_name, ar.assigned_approver_id, ar.status AS stage_status
FROM cost_estimates ce
LEFT JOIN approval_instances ai ON ai.entity_type = 'cost_estimate' AND ai.entity_id = ce.id
LEFT JOIN approval_records ar ON ar.instance_id = ai.id
WHERE ce.id = 1
ORDER BY ar.stage_order;

-- Notifications sent?
SELECT user_id, title, message, created_at FROM notifications ORDER BY created_at DESC LIMIT 20;

-- Audit trail
SELECT action, actor_id, details_json, created_at FROM approval_audit_log ORDER BY created_at DESC LIMIT 20;
```

### 10.5 Common issues

| Symptom | Likely cause |
|---------|--------------|
| Submit returns 422 "No workflow" | No matching rule or inactive workflow for entity type/amount |
| Pending inbox empty for manager | Wrong user token; or not current assignee (check `assigned_approver_id`) |
| Second manager never notified | Escalation not elapsed yet; check `current_notified_at` + `stage_timeout_hours` |
| Admin endpoints 403 | Token missing `admin` role |
| No email sent | `EMAIL_ENABLED=false` or SMTP not configured |

### 10.6 Testing escalation quickly

Lower timeouts for testing:

1. Set workflow stage `timeout_hours: 1`
2. Submit a document
3. In DB, backdate `approval_records.current_notified_at` by 2 hours
4. Trigger scheduler manually or wait for hourly job
5. Verify `assigned_approver_id` changed to next priority user

Or run the escalation function in a Python shell:

```python
import asyncio
from app.core.db import AsyncSessionLocal
from app.services.role_assignee import process_assignee_escalations

async def run():
    async with AsyncSessionLocal() as db:
        await process_assignee_escalations(db)
        await db.commit()

asyncio.run(run())
```

---

## 11. Key Source Files

| File | Responsibility |
|------|----------------|
| `backend/app/services/approval_engine.py` | Core approval logic |
| `backend/app/services/role_assignee.py` | Role → user resolution, escalation |
| `backend/app/routers/approvals.py` | Approval API routes |
| `backend/app/routers/admin.py` | Workflow + role member admin API |
| `backend/app/models/approval.py` | Workflow and runtime ORM models |
| `backend/app/seed.py` | Default workflows and role members |
| `backend/app/utils/scheduler.py` | Hourly escalation job |
| `backend/app/utils/notifications.py` | In-app + email notifications |
| `frontend/src/services/api.ts` | Frontend API client |
| `frontend/src/pages/EstimateForm.tsx` | Create/edit/submit estimates |
| `frontend/src/pages/PendingApprovals.tsx` | Approver inbox |
| `frontend/src/pages/AdminWorkflows.tsx` | Admin workflow list |

---

## 12. Extending the Engine

### Add a new document type

1. Create SQLAlchemy model (e.g. `leave_applications`)
2. Add Alembic migration
3. Create service + router (CRUD)
4. Register router in `main.py`
5. Add entity to `ENTITY_HANDLERS` in `approval_engine.py`
6. Extend `_build_snapshot()` for the new type
7. Create workflow templates with matching `entity_type`
8. Add frontend pages

### Add a new approver role

1. `POST /api/admin/role-members` for each user
2. Reference role name in `approval_workflow_stages.approver_role`
3. Users authenticate with that role in their Bearer token

### Production deployment

- Set `DATABASE_URL` to Azure SQL connection string
- Set `AUTH_ENABLED=true` and configure Azure AD
- Set `EMAIL_ENABLED=true` with SMTP or Azure Communication Services
- Run `alembic upgrade head` on deploy

---

## Quick Reference Card

```
Create doc     → POST /api/cost-estimates
Submit         → POST /api/documents/cost_estimate/{id}/submit
My inbox       → GET  /api/my-pending-approvals
Approve        → POST /api/approvals/{instance}/stages/{order}/approve
Reject         → POST /api/approvals/{instance}/stages/{order}/reject
Admin workflows→ GET  /api/admin/workflows
Role members   → GET  /api/admin/role-members
API docs       → http://localhost:8000/docs
Local DB       → backend/iae.db
Run tests      → pytest tests/ -v
```

---

*Last updated: June 2026 — reflects role-based assignee escalation feature.*
