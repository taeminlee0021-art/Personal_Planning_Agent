# Personal Planning Agent

## Project Goal

Build a personal AI planning web application that helps the user organize tasks,
fixed schedules, and personal goals into realistic daily and weekly plans.

This project is not intended to be a simple Todo application.

The main goal is to build a practical AI Agent while learning and demonstrating:

- LLM tool calling
- Agent planning
- State management
- Structured outputs
- Human-in-the-loop approval
- Agent tracing
- External API integration
- Separation between deterministic application logic and LLM reasoning

The application must be usable from both desktop and mobile browsers.

There will be NO native iPhone application.

The web UI must be responsive and comfortable to use on:

- Desktop browsers
- Mac browsers
- iPhone Safari
- Android mobile browsers


# Core User Experience

The user should be able to describe goals naturally, select existing items, or
enter structured fields directly. Natural language is optional, not mandatory.
All input methods share application validation and services. Ordinary data entry
must not require an LLM call. Phase 1 supports CLI menu selection and in-memory
task entry; persistent task/schedule/preference forms belong to later phases.

Example:

User:

"I want to exercise 3 times this week,
work on my resume twice,
and spend 4 hours studying AI Agents.
I already have plans on Thursday evening."

The system should:

1. Read existing tasks
2. Read fixed schedules
3. Read user preferences
4. Find available time slots
5. Consider priorities and deadlines
6. Generate a realistic weekly plan
7. Present the proposed plan to the user
8. Save or modify plans only after appropriate approval


The application must also support replanning.

Example:

User:

"I couldn't exercise today."

The Agent should:

1. Inspect today's plan
2. Identify the unfinished task
3. Inspect the remaining week's schedule
4. Find appropriate alternative time slots
5. Propose a change
6. Wait for user approval
7. Apply the change only after approval


# Technology Stack

## Backend

Use:

- Python 3.12+
- FastAPI
- OpenAI API
- OpenAI Agents SDK where appropriate
- SQLAlchemy
- Pydantic
- SQLite for the initial version
- pytest

The backend owns all Agent logic.

Never expose the OpenAI API key to the frontend.


## Frontend

Use:

- Next.js
- TypeScript
- React
- Tailwind CSS

The UI must be responsive from the beginning.

Use mobile-first responsive design.

Primary target widths:

- Mobile: 375px+
- Tablet: 768px+
- Desktop: 1024px+

Do not create a separate mobile application.

The same web application must work well on iPhone Safari.


# Repository Structure

Prefer a simple monorepo structure.

Example:

personal-planning-agent/

  AGENTS.md
  README.md

  backend/
    app/
      main.py
      api/
      agents/
      models/
      schemas/
      services/
      repositories/
      tools/
      core/
    tests/
    requirements.txt
    .env.example

  frontend/
    app/
    components/
    lib/
    types/
    package.json

Avoid unnecessary complexity.


# Product Scope

The initial MVP should contain only the following major features.

1. Task Management
2. Fixed Schedule Management
3. User Planning Preferences
4. AI Planning Agent
5. Weekly Plan
6. Replanning
7. Human Approval
8. Responsive Web UI


# Task Management

A Task represents something the user wants to accomplish.

Examples:

- Exercise
- Write resume
- Study AI Agents
- Study real estate
- Practice piano


Minimum Task fields:

- id
- title
- description
- estimated_minutes
- priority
- due_date
- status
- category
- weekly_target_count
- created_at
- updated_at


Priority values:

- LOW
- MEDIUM
- HIGH


Status values:

- TODO
- PLANNED
- COMPLETED


The user must be able to:

- Create a task
- View tasks
- Edit a task
- Mark a task as completed
- Delete a task


# Fixed Schedules

Fixed schedules represent events that the planning Agent must not move.

Examples:

- Work
- Hospital appointment
- Meeting
- Dinner appointment
- Family event


Fields:

- id
- title
- start_datetime
- end_datetime
- description
- fixed


The planning engine must never place generated plans on top of fixed schedules.


# User Preferences

Store explicit planning preferences in the database.

Do not use LLM memory for information that can be represented deterministically.

Initial preferences:

- weekday_available_from
- weekday_available_until
- weekend_available_from
- weekend_available_until
- max_daily_planning_minutes


Possible future preferences may include:

- preferred exercise time
- preferred study time
- minimum break between activities
- preferred planning intensity

Do not implement future preferences until needed.


# Planning Model

A generated plan represents an actual scheduled block.

Suggested fields:

- id
- task_id
- title
- start_datetime
- end_datetime
- status
- source
- created_at
- updated_at


Possible source values:

- MANUAL
- AGENT


# Planning Agent

Start with ONE Agent only.

Do not implement a multi-agent architecture in the MVP.

The initial Agent should be called:

PlanningAgent


The PlanningAgent is responsible for:

- Understanding natural-language planning requests
- Determining which information is required
- Selecting appropriate tools
- Evaluating priorities
- Creating planning strategies
- Explaining proposed changes
- Requesting approval when necessary


# Agent Tools

Start with a minimal set of tools.

Read tools:

- get_tasks
- get_fixed_schedules
- get_preferences
- get_current_plan
- get_available_time_slots


Write/action tools:

- create_plan
- update_plan
- delete_plan
- mark_task_completed


Do not expose raw database access directly to the Agent.

Tools should call normal application services.


# Important Architecture Principle

Do NOT use the LLM for deterministic calculations.

Use normal Python code for:

- Date calculations
- Time arithmetic
- Schedule overlap detection
- Available-time calculation
- Database CRUD
- Input validation
- Constraint validation
- Duration calculations


Use the LLM primarily for:

- Understanding user intent
- Choosing tools
- Prioritization decisions
- Planning strategy
- Resolving ambiguous natural-language requests
- Explaining plans
- Deciding when replanning may be useful


General rule:

LLM = reasoning and decisions

Code = calculation, validation, and execution


# Planning Flow

Example:

User asks:

"Plan my week."


Expected Agent flow:

1. get_tasks()
2. get_fixed_schedules()
3. get_preferences()
4. get_current_plan()
5. calculate available time through application logic
6. decide how tasks should be distributed
7. create a proposed plan
8. present the result


The Agent must not blindly generate arbitrary datetime values without checking constraints.


# Replanning Flow

Example:

User:

"I couldn't do my resume work today."


Expected flow:

1. Identify today's relevant planned item
2. Inspect task status
3. Check remaining available time
4. Consider deadline and priority
5. Generate an alternative
6. Present the proposed change
7. Wait for approval
8. Apply the change


# Human-in-the-Loop

The Agent must not silently make significant changes to existing schedules.

Read-only operations do not require approval.

Creating a completely new plan may be presented as a proposal before saving.

Changes to existing plans should normally require approval.


Examples requiring approval:

- Moving an existing plan
- Deleting an existing plan
- Replacing several planned activities
- Large-scale weekly replanning


Example UI:

AI:

"Move Wednesday's exercise session to Friday at 8 PM?"

Buttons:

[Apply]
[Cancel]


Only Apply should execute the write operation.


# Agent Action Model

Consider representing pending Agent actions explicitly.

Example:

PendingAction

- id
- action_type
- payload
- explanation
- status
- created_at


Status:

- PENDING
- APPROVED
- REJECTED
- EXECUTED


This allows the UI to display Agent proposals before execution.


# REST API

Keep APIs simple.

Suggested initial endpoints:


## Tasks

POST   /api/tasks
GET    /api/tasks
GET    /api/tasks/{id}
PUT    /api/tasks/{id}
DELETE /api/tasks/{id}


## Schedules

POST   /api/schedules
GET    /api/schedules
PUT    /api/schedules/{id}
DELETE /api/schedules/{id}


## Preferences

GET    /api/preferences
PUT    /api/preferences


## Plans

GET    /api/plans
GET    /api/plans/today
GET    /api/plans/week


## Agent

POST   /api/agent/messages


## Agent Actions

POST /api/agent/actions/{action_id}/approve
POST /api/agent/actions/{action_id}/reject


Do not implement excessive endpoints before they are required.


# Web UI

The application should initially contain four main areas.


## 1. Today

Show today's planned activities.

Example:

Today

09:00  Work
20:00  Exercise
21:30  AI Agent Study


The layout must work well on iPhone-width screens.


## 2. Tasks

Show current goals and progress.

Example:

Exercise
2 / 3 this week

Resume
1 / 2 this week

AI Agent Study
2h / 4h


## 3. Weekly Plan

Show the current weekly schedule.

On desktop:

A weekly calendar-style layout may be used.

On mobile:

Do NOT force a desktop calendar grid into the screen.

Prefer:

- Vertical day cards
- Day tabs
- Agenda view

The mobile layout must remain readable without horizontal scrolling.


## 4. Agent

Provide a chat-like interface.

Example:

User:

"This week feels too busy.
Make it a little lighter."

Agent:

"Friday currently contains three personal activities.
I recommend moving exercise to Saturday morning.

Apply this change?"

[Apply]
[Cancel]


# Responsive Design Requirements

Responsive behavior is a core requirement, not a later enhancement.

Every new frontend component must be tested mentally and visually for both:

- Desktop
- Mobile


For mobile:

- Avoid tiny text
- Avoid horizontal scrolling
- Use touch-friendly controls
- Keep primary buttons easy to tap
- Stack panels vertically
- Use bottom navigation if appropriate
- Avoid complex desktop tables


Recommended mobile navigation:

Today
Tasks
Week
Agent


Desktop navigation may use a sidebar.


# Authentication

The MVP is intended for a single personal user.

Do NOT build a complex authentication system initially.

For local development, authentication may be omitted.

Authentication can be introduced later when the application is deployed publicly.


# Database

Start with SQLite.

Use SQLAlchemy so migration to PostgreSQL remains straightforward.

Do not introduce PostgreSQL, Redis, or cloud databases during the initial phase unless required.


# Security

Mandatory rules:

- Never commit API keys
- Never place API keys in frontend code
- Never expose OpenAI credentials through browser requests
- Use environment variables
- Add .env to .gitignore
- Provide .env.example without secrets
- Validate incoming API data with Pydantic
- Do not trust Agent-generated arguments without backend validation


# Observability

Agent behavior must be inspectable during development.

Log or trace:

- User request
- Agent invocation
- Selected tool
- Tool arguments
- Tool result
- Agent final response
- Errors
- Execution duration

Where practical, also capture:

- model
- input token usage
- output token usage

Avoid logging sensitive data unnecessarily.


# Cost Awareness

This is a personal project using paid OpenAI API calls.

Avoid unnecessary LLM calls.

Do not ask the LLM to perform operations that normal code can perform.

Keep prompts reasonably small.

Do not send the complete database history to the model on every request.

Record token usage where practical so cost can later be evaluated.


# Testing

Tests are required for important deterministic behavior.


## Unit Tests

At minimum test:

- Task validation
- Time overlap detection
- Available-time calculation
- Plan constraint validation
- Fixed-schedule protection


## Integration Tests

Test:

- Database CRUD
- Tool execution
- FastAPI endpoints


## Agent Scenario Tests

Create repeatable scenarios.


Scenario 1:

Given:

- Exercise three times
- Several fixed schedules

The Agent should generate a plan without schedule conflicts.


Scenario 2:

A planned activity is missed.

The Agent should propose a valid alternative time.


Scenario 3:

The Agent proposes a conflicting time.

Backend validation must reject it.


Scenario 4:

The Agent proposes moving an existing plan.

The database must remain unchanged until user approval.


# Development Phases

Do not build the entire product at once.


## Phase 1 - Agent CLI Prototype

Build only:

- Python project
- OpenAI configuration
- PlanningAgent
- Mock tasks
- Mock schedules
- Mock preferences
- Read tools
- CLI interaction

Goal:

The user can type:

"Plan my week."

The Agent calls tools and produces a reasonable plan.

No database.

No FastAPI.

No frontend.


## Phase 2 - Core Planning Engine

Add deterministic planning utilities:

- Time range representation
- Overlap detection
- Available-time calculation
- Plan validation

Add unit tests.


## Phase 3 - Database

Add:

- SQLite
- SQLAlchemy
- Task persistence
- Schedule persistence
- Preferences
- Plans

Replace mock tools with database-backed services.


## Phase 4 - FastAPI

Expose backend functionality through REST APIs.

Add:

- API validation
- Exception handling
- Integration tests


## Phase 5 - Human-in-the-Loop

Implement:

- Pending Agent actions
- Approval
- Rejection
- Execution after approval


## Phase 6 - Web Frontend

Create Next.js responsive frontend.

Implement:

- Today
- Tasks
- Weekly Plan
- Agent Chat


The frontend must be usable on iPhone Safari from the first usable version.


## Phase 7 - Deployment

Only after local MVP works correctly.

Consider deploying:

Frontend:
- Vercel or similar

Backend:
- appropriate Python hosting

Database:
- migrate from SQLite if required

Do not prematurely optimize deployment.


# Explicitly Out of Scope for MVP

Do NOT implement the following unless specifically requested:

- Native iPhone application
- Swift
- SwiftUI
- Multi-Agent architecture
- Vector database
- RAG
- Voice interaction
- Location-based planning
- Google Calendar integration
- Apple Calendar integration
- Outlook Calendar integration
- Email integration
- Push notifications
- Complex authentication
- Multiple users
- Social login
- Investment management
- Asset management
- Recommendation engine
- Long-term autonomous behavior


These may be added later.


# Coding Principles

Codex must follow these rules:

1. Read this AGENTS.md before making architectural decisions.

2. Inspect the existing codebase before modifying files.

3. Work phase-by-phase.

4. Do not automatically continue to later phases.

5. Prefer simple solutions.

6. Avoid premature abstraction.

7. Avoid unnecessary dependencies.

8. Explain why a new major dependency is required before adding it.

9. Keep Agent logic separate from business logic.

10. Keep database access out of Agent prompts.

11. Validate every Agent-generated action before execution.

12. Write tests for deterministic planning logic.

13. Never expose secrets.

14. Do not implement features listed as out of scope.

15. Keep the frontend responsive.

16. Mobile usability is a required acceptance criterion.

17. After each task:
    - run relevant tests
    - report changed files
    - report test results
    - mention unresolved issues


# First Codex Task

If the repository is empty, do NOT build the whole application.

Start with Phase 1 only.

Perform:

1. Initialize the backend Python project.
2. Create a clean minimal project structure.
3. Configure OpenAI API access through environment variables.
4. Add .env.example.
5. Add .gitignore.
6. Implement PlanningAgent.
7. Create mock Task, Schedule, and Preference data.
8. Implement minimal read tools.
9. Create a CLI entry point.
10. Allow a user to type a natural-language planning request.
11. Let the Agent inspect mock data through tools.
12. Return a proposed weekly plan.
13. Add minimal tests where appropriate.
14. Add setup and run instructions to README.md.

Do not start Phase 2.

When Phase 1 is complete:

- run the tests
- explain the architecture
- list created files
- show how to run the application
- explain how the Agent and tool calls work
- stop and wait for the user's next instruction


# Project Updates

Keep AGENTS.md current after each task: accepted requirements, architecture
choices, current phase, verification results, and unresolved work. Never record
secrets or claim planned work is already implemented.

## 2026-09-09 - Phase 1 implementation

- User requirement: support natural language, selection, and direct field entry.
- Local Git initialized on main; origin points to
  https://github.com/taeminlee0021-art/Personal_Planning_Agent.git.
  Remote was empty when inspected. Initial local commit: 1b7b277.
  No push has been performed.
- Implemented a single PlanningAgent using the official OpenAI Python SDK
  Responses API; five allowlisted read tools delegate to MockPlanningService.
- CLI supports free text, a preset planning request, direct task entry,
  and mock data inspection. Direct entry and inspection make no API calls.
- Data is session-only. Proposals are structured task/slot assignments with
  backend reference, duplicate, deadline and target checks; nothing is saved.
- Phase 1 slots are authored mock examples for days after today within the
  current Asia/Seoul week, one task per slot. Thursday dinner is excluded.
  Slot fixtures are deliberately limited and may not accommodate all goals.
  Duration is capped at 120 minutes for this prototype. General availability
  and overlap engines remain Phase 2; do not implement them automatically.
- Environment variables configure API key and model. No model is silently chosen.
- Metadata-only trace logs show request length, tool names, empty arguments,
  result sizes, response counts, usage and duration. Raw personal content is omitted.
- Dependencies: openai (API), pydantic (validation), python-dotenv (local config),
  pytest (tests). Agents SDK is deferred while a small explicit loop is sufficient.
- Source files: backend/app/{cli,agent,models,services,tools}.py, package initializer,
  backend/pyproject.toml, backend/.env.example, backend/tests/test_planning.py,
  root .gitignore and README.md.
- Verification: 19 offline tests passed with Python 3.14.5.
  CLI --show-data and Git ignore checks passed; staged whitespace check passed.
  Real paid API invocation has not been tested.
- Environment: sandbox Git creation caused helper refresh errors and differing
  ownership; subsequent work used approved host execution with per-command
  Git safe.directory restricted to this project. A persistent safe.directory
  entry now trusts only this project path for normal Git use. Host Python defaults to 3.10;
  project virtual environment explicitly uses installed Python 3.14.5.
- Stop after Phase 1; Phase 2 requires the user's next instruction.


## 2026-09-09 - Phase 2 core planning engine

The user authorized the next phase after Phase 1. This entry supersedes Phase 1
fixture-slot limitations; earlier entries remain historical records.

- Added backend/app/planning.py with immutable, timezone-aware half-open TimeRange,
  overlap detection, busy-range subtraction, validated planning preferences,
  daily budget accounting, available intervals, candidate generation and full
  additive plan validation. No new dependencies.
- All dates normalize to Asia/Seoul (+09:00). Naive datetimes and invalid or
  overnight preference windows are rejected. Fixed events can cross midnight.
  Touching activities are allowed. Existing cross-midnight plans consume each
  day's proportional budget. Fixed schedules occupy time but do not consume
  personal planning minutes.
- Replaced authored slots with calculated candidates excluding fixed events and
  existing plans. Today's remaining time is included. Candidate starts use the
  first whole minute of each free interval, then 30-minute clock boundaries.
  This limits model context; it is not exhaustive minute-by-minute scheduling.
- Candidates are alternatives and may overlap. Backend revalidates the complete
  proposal against current data and time, availability hours, fixed schedules,
  existing/proposed overlaps, duration, deadlines, weekly targets and daily limit.
  Existing plans count toward weekly targets and daily minutes.
- Data remains in memory, with a frozen week per CLI session. Restart a session
  after the week changes. No database, REST API, approval writes, or frontend added.
  Task duration remains 1-120 minutes in the CLI; proposals allow up to 49 blocks.
- API key handling is unchanged: backend environment only, .env ignored, no key
  in prompts, output or application logs. No real paid API calls were performed.
- Updated service integration, Agent instructions, CLI phase label, existing
  tests and README. Added backend/tests/test_engine.py.
- Verification: 54 offline tests passed on Python 3.14.5, including time boundary,
  timezone, overlapping/nested busy ranges, current-day availability, weekend,
  fixed schedule protection, existing-plan budget/target use, stale proposals,
  no writes before approval, and direct entry without API calls.
- Phase 2 complete after final verification. Do not start Phase 3 automatically.


## 2026-09-09 - Phase 3 SQLite persistence

The user authorized Phase 3. This entry supersedes the Phase 2 in-memory-only
limitation. Phase 4 has not been started.

- Added SQLAlchemy 2.0 as the sole new direct dependency for persistence,
  explicit transactions and a portable table-based storage layer. SQLite remains
  the database. SQLAlchemy Core is used; no unnecessary ORM abstraction.
- Added tasks, schedules, singleton preferences and plans tables with relational
  fields, foreign keys and basic check constraints. IDs are database-generated
  and are not reused. Datetimes store UTC and are returned with explicit offsets;
  CLI row output uses Asia/Seoul.
- Added database.py (tables, connection/transaction management, Repository),
  inputs.py (Pydantic structured writes), storage_service.py (application CRUD),
  and tests/test_storage.py. Updated services.py, CLI, tool descriptions,
  Agent wording, pyproject.toml, .gitignore and README.
- CLI defaults to backend/data/planning.db; --database selects another file.
  First run creates empty tables and default preferences only, no seeded tasks
  or schedules. --demo explicitly preserves the former memory-only sample mode.
- Direct CLI input supports task creation/edit/completion/deletion, fixed schedule
  CRUD, preference editing, and manual plan creation/edit/completion/deletion.
  These explicit user operations bypass the LLM and validate before saving.
  Datetime input without an offset is explicitly labeled as Korean local time.
- Agent read tools use DB services and no raw SQL/database handles enter prompts.
  All Agent proposals remain PROPOSED_NOT_SAVED; no Agent write tools, pending
  actions, approval execution, REST API or frontend were introduced.
- Reused the Phase 2 engine through a shared PlanningSnapshot. DB reads obtain
  consistent transaction snapshots and recompute the current week on each call.
  Writes acquire BEGIN IMMEDIATE before reading/validating to serialize conflicts;
  failures roll back the entire transaction, including related task status updates.
- Linked plans prevent task deletion and scheduling-field edits. Fixed schedule
  or preference edits that would invalidate saved plans are rejected.
  Renaming a task does not retroactively rename stored plan titles.
- Task PLANNED/TODO follows remaining planned blocks. Completing one block does
  not complete the recurring task. Explicitly completing a task excludes it from
  new proposals while preserving its existing blocks. Completed blocks still
  count toward the week's target and daily time use.
- Security retained: API keys are read only from backend environment/.env,
  never stored in DB or intentionally logged/sent in prompts. SQL parameter
  values are hidden on database errors. SQLite files and journal/WAL sidecars
  are ignored by Git. Real paid API execution remains untested.
- Verification: 82 offline tests passed on Python 3.14.5. Coverage includes
  restart persistence for all four entities, direct CLI process restart,
  database CRUD, input validation, foreign-key enforcement, rollback after a
  second write fails, concurrent conflicting saves, stale proposal rejection,
  unchanged DB after Agent reads/proposals, timezone round trips and week rollover.
- Remaining limitations: no schema migrations yet (new schema is created only);
  no DB authentication/encryption layer; this remains a local single-user app.
  No push performed. Stop after Phase 3; Phase 4 requires the next user instruction.


## 2026-09-09 - Phase 4 FastAPI REST layer

The user authorized Phase 4. Phase 5 approval actions and Phase 6 product UI have
not been started.

- Added FastAPI for HTTP routing, validation and generated OpenAPI documentation;
  Uvicorn for the local ASGI server. Declared httpx explicitly as a test dependency.
  Existing SQLAlchemy storage and deterministic planning services remain in charge.
- Added app/main.py, api/{routes,schemas,__init__}.py, errors.py and test_api.py.
  Updated shared task fields, storage service creation fields and today query,
  repository not-found error type, dependency definitions and README.
- Exposed task CRUD, schedule create/list/update/delete, preference get/replace,
  plan all/today/week queries and POST /api/agent/messages. Task PUT updates only
  supplied fields; due_date=null clears its deadline. Preference PUT replaces
  settings and uses defaults for omitted fields. New API tasks start as TODO.
- API plan writes and Agent approval/rejection endpoints remain absent. Existing
  explicit manual CLI writes remain available. Agent requests return validated
  PROPOSED_NOT_SAVED proposals without modifying stored plans.
- All endpoints use Pydantic request/response schemas, reject unknown body fields
  and require explicit datetime offsets. Today/week queries use Asia/Seoul.
  Not found maps to 404, conflicts 409, validation 422, Agent failure 502,
  DB/config unavailability 503 and unexpected failures 500.
- Error responses use a documented error.code/error.message envelope. Rejected
  input values, raw external API responses, SQL parameters and exception payloads
  are not echoed. Middleware handles unexpected errors before raw ASGI logging;
  logs retain error type only. Responses use Cache-Control: no-store.
- API key/model are read only on the backend. Request schemas provide no API-key
  field, .env is not served, and keys never enter Agent prompt/tool input or DB.
  No real paid OpenAI call was made; SDK calls were mocked in integration tests.
- Application factory/lifespan defers DB creation until server startup and closes
  the engine on shutdown. Synchronous DB/Agent routes use FastAPI's worker pool;
  no write transaction spans an external API call. CLI and server share the
  default backend/data/planning.db file. No authentication/CORS/public hosting.
- Run locally: python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
  using the project virtual environment. /docs is development API documentation,
  not the eventual responsive web UI.
- Verification: 124 offline tests passed on Python 3.14.5. Coverage includes HTTP
  CRUD and restart persistence, rollback on conflicts, status codes, explicit
  timezone inputs, today/week reads, Agent tool-loop/no-write behavior, OpenAPI,
  malformed/upstream/internal errors and fake-secret non-disclosure.
  Actual Uvicorn loopback HTTP create/read/delete/today/docs smoke passed using
  a temporary DB; the temporary server stopped cleanly, real app DB untouched.
- Known issue: two upstream Starlette test-client deprecation warnings (httpx and
  AnyIO BlockingPortal); tests pass. No schema migrations, product web UI or
  approval execution yet. No Git push. Stop after Phase 4.


## 2026-09-11 - Phase 5 human approval

The user authorized Phase 5 and resumed final review on September 11.
This entry supersedes earlier statements that approval support is absent.
Phase 6 has not been started.

- Added pending_actions table and actions.py with validated review models,
  immutable proposal payload, internal task baselines, status/timestamps and results.
  Existing databases gain only the new table; old tables/data remain intact.
- Structured proposals now support creation assignments and MOVE/DELETE changes
  to unfinished current-week plans. Exact before/after values are shown. Fixed
  schedules and completed plans cannot be changed through Agent actions.
- API/CLI Agent requests persist a PENDING action, returning action_id, without
  changing tasks/schedules/preferences/plans. Empty proposals have no action row
  and return PROPOSED_NOT_SAVED with action_id=null. Demo mode has no approvals.
- Added pending list, action detail, approve and reject APIs under /api/agent/actions.
  Decision bodies are empty or {}; payload overrides are rejected.
  CLI menu 9 shows the review followed by apply-all/reject/back choices in Korean.
- Approval re-reads current state under BEGIN IMMEDIATE, checks referenced task
  baselines and target plan snapshots, then validates time/week, availability,
  fixed schedules, overlaps, duration, deadlines, weekly counts and daily budgets.
  Prior-week plans crossing midnight still consume their overlapping day's budget.
- Stale or conflicting proposals return 409 and remain PENDING for rejection or
  replacement. No approval-time LLM call and no silent rewriting of the review.
- PENDING -> APPROVED -> EXECUTED and all related writes occur in one transaction.
  Failure rolls back the entire operation to PENDING. Rejection changes only
  action state. Repeated approve/reject is idempotent; conflicting terminal-state
  transitions are refused. Created/moved plans use source=AGENT; moves preserve IDs.
- Agent output schema requires all root fields including changes. The Agent has
  read tools only and cannot approve itself. API key/error protection is unchanged.
- Changed database, models, Agent, services, API models/routes/main and CLI.
  Added actions.py and tests/test_actions.py; updated API regressions and README.
  No new dependencies.
- Verification: 153 tests passed on Python 3.14.5. Tested restart preservation,
  prior-schema upgrade, preapproval no-write behavior, missed activity moves,
  deletion/mixed changes, stale inputs, concurrent duplicate/conflicting approval,
  rollback, payload override rejection, CLI decisions, week boundaries and no-op moves.
- Real Uvicorn loopback HTTP approval smoke passed using a temporary DB and mock
  Agent: pending review, no early writes, explicit apply and idempotent retry.
  Temporary server stopped; real application DB untouched and no paid API calls.
- Known limitations: two upstream Starlette test deprecation warnings remain;
  real model execution is untested; general schema migrations, partial approvals,
  automatic undo and responsive frontend are not implemented. Invalid pending
  actions remain listed until rejected. No Git push. Stop after Phase 5.

## 2026-09-11 - Phase 6 responsive web UI

The user authorized Phase 6 after completion of Phase 5. This entry supersedes
statements that the responsive frontend is absent. Phase 7 has not been started.

- Added a Next.js 16.2 / React 19 / TypeScript / Tailwind frontend under frontend/.
  It uses the bundled Vinext-compatible Sites starter and pnpm 11.19 lockfile.
  No backend dependency or database schema changed.
- Implemented the four product areas in one responsive application: Today, Tasks,
  Weekly Plan and PlanningAgent. Desktop uses an accessible sidebar; widths below
  768px use a touch-friendly bottom navigation with iPhone safe-area padding.
- Today reads the current plan, planned minutes and active goal progress. Tasks
  supports validated create, edit, complete/reopen and guarded delete operations.
- Weekly Plan renders vertical day cards on mobile and a seven-column overview on
  large screens. Fixed schedules can be created, edited and guarded-deleted;
  existing deterministic backend validation remains authoritative. Planning
  availability preferences can be edited in Asia/Seoul time.
- PlanningAgent chat calls the existing backend Agent endpoint. Exact creation,
  move and delete proposals are displayed as persisted PENDING action reviews.
  Apply and Reject call the Phase 5 approval endpoints; no change is applied by
  the browser before explicit approval.
- Added loading, empty, retry, conflict and success feedback. Destructive actions
  use confirmation dialogs. Input controls use the bundled accessible primitives;
  main copy is Korean and main body/control text remains touch-readable.
- Added a same-origin /api server proxy. The backend address is server-only via
  BACKEND_API_URL and defaults to http://127.0.0.1:8000, so no OpenAI key enters
  browser code and FastAPI CORS remains closed. frontend/.env.example documents
  the optional override.
- Added two WebMCP tools when the browser supports the proposed API: read the task
  list and create a validated task. Unsupported browsers ignore registration.
  A supported WebMCP validation context was unavailable and WebMCP was not an
  explicit user requirement.
- Updated product metadata, favicon, package identity, root/frontend README files,
  and removed unused starter placeholder assets. No social-preview image or
  deployment was requested, so none was added and the Site was not published.
- Verification: TypeScript `tsc --noEmit` passed; the production Vinext build
  passed with `/` and `/api/:path+`; all 153 backend tests passed on Python 3.14.5
  with the same two upstream Starlette warnings. A live local FastAPI + frontend
  smoke verified same-origin task create/update/delete, schedule create/delete,
  and preferences/plan reads. Temporary smoke records were removed; the real DB
  returned zero tasks and schedules afterward. No paid OpenAI call was made.
- Environment note: the official Sites install/build wrappers could not acquire
  their Windows flock/spawn paths. The identical bundled pnpm version and verified
  starter lockfile were used directly; install, typecheck and build succeeded.
- Local preview follow-up: Vinext dev could stall before binding port 5173 and later
  exit with workerd ECONNRESET on this Windows host. The default `pnpm dev` now
  uses native Next.js on 127.0.0.1:5173; `pnpm dev:sites` retains the Sites preview.
- Remaining limitations: real model execution is still untested; there are no
  frontend component tests, authentication, public deployment, general schema
  migrations, partial approvals or automatic undo. Phase 7 requires the user's
  next instruction.


## 2026-09-11 - Phase 7 deployment preparation

- The user authorized completion of all remaining MVP work, including live model verification, source control and deployment.
- Configured gpt-5-nano with low reasoning effort and a 6000-token response ceiling. The first live synthetic-data run reached all five read tools but exhausted its original response budget; after the adjustment, a second real Responses API run completed with a validated proposal. No stored personal tasks or schedules were transmitted during this smoke test.
- Added optional server-to-server authentication with APP_INTERNAL_TOKEN. When configured, every /api route rejects direct requests without the matching X-Internal-Token header; /health remains available for hosting checks. The Next.js proxy adds the token only on the server, so it is not exposed to browser JavaScript.
- Added PLANNING_DATABASE_PATH for production persistent storage and a Render Blueprint for a Singapore Python web service with a 1 GB persistent disk, gpt-5-nano, secret prompts and a health check. Creating that paid Render service still requires the user's provider login and payment confirmation.
- Registered the existing frontend as a private Sites project and stored its project_id in frontend/.openai/hosting.json. Configured its APP_INTERNAL_TOKEN secret. BACKEND_API_URL cannot be set and the Site cannot be usefully published until the backend has a production URL.
- Generated a random local server-to-server token in ignored backend/.env and frontend/.env.local. The previously pasted OpenAI key remains compromised and must be revoked and replaced locally before production deployment.
- Verification: a real gpt-5-nano tool-calling proposal completed; 154 backend tests passed with the existing two upstream warnings; TypeScript checking and the production Vinext build passed. Local security smoke returned /health 200, direct unauthenticated backend API 401 and authenticated frontend proxy 200.
- Remaining external blockers: revoke/create an OpenAI key, approve a paid persistent Render service, enter OPENAI_API_KEY and APP_INTERNAL_TOKEN in Render, then provide its URL for Sites BACKEND_API_URL and private publication. Browser automation was unavailable, so these account and payment steps were not performed automatically.

## 2026-09-11 - Free cloud deployment path

- The user chose the no-cost cloud option after rotating the previously exposed API key.
- Kept SQLite as the local default and added production PostgreSQL support through
  DATABASE_URL. Standard postgres/postgresql URLs are normalized to SQLAlchemy's
  psycopg 3 driver; credentials remain out of logs and source control.
- UTC timestamps use timezone-aware PostgreSQL columns while retaining the existing
  SQLite round-trip behavior. The fixed-schedule check is portable across both
  databases. PostgreSQL writes take a transaction-scoped advisory lock so approval
  validation retains the existing single-writer invariant.
- Added psycopg 3 as the only new backend dependency. DATABASE_URL takes precedence
  over the optional local PLANNING_DATABASE_PATH.
- Changed render.yaml to the free Singapore web-service plan, removed the paid
  persistent disk, and made DATABASE_URL a required deployment secret. Durable
  production data is intended for Neon Free PostgreSQL.
- Verification: 155 backend tests passed on Python 3.14.5 with the same two upstream
  warnings. PostgreSQL metadata compiled successfully into nine DDL statements.
- External deployment still requires creating/selecting the user's Neon project,
  entering its connection string and the backend secrets in Render, then setting
  the deployed backend URL in Sites and privately publishing the registered frontend.
- Pushed the free-deployment changes to origin/main in commit 7a09a1f. The existing
  frontend commit 7098a5c was pushed to the private Sites source repository and
  saved as Sites version 1 using remote-build fallback after the Windows packaging
  helper could not start. It has not been deployed because BACKEND_API_URL is not
  available yet.
- The user completed Neon login, but the Windows browser automation runtime exited
  twice during state initialization. The remaining account UI steps must therefore
  be completed by the user: copy the pooled Neon URL into the Render Blueprint,
  enter the existing server secrets, deploy, and return the public backend URL.
- The user completed the Render Blueprint and provided
  https://personal-planning-agent-api-64ij.onrender.com. Production verification
  returned 200 from /health and 401 from a direct unauthenticated /api/tasks call.
  Sites BACKEND_API_URL now points to that Render origin while the existing secret
  APP_INTERNAL_TOKEN remains server-side.
- Private Sites deployment version 1 succeeded with environment revision 2. The
  owner-only production URL is
  https://personal-planning-agent.team621.chatgpt.site.

## 2026-09-11 - Local Today quick entry and recurring settings

- The user requested that feature changes remain local until several changes are
  ready for one later deployment. No commit, push, Sites upload or deployment was
  performed for this feature.
- Added a primary Today checklist with a single-line quick-entry field. Pressing
  Enter saves a manual item immediately without an LLM call; items can be completed,
  reopened and deleted. Timed plan blocks and the Agent request remain available
  as secondary Today content.
- Added a Settings area for DAILY rules and WEEKLY rules with one or more selectable
  weekdays. Active rules materialize exactly one Today item on a matching date when
  Today data is requested. Existing generated items retain their title and history
  after a rule is edited or deleted.
- Added recurring_tasks and today_items tables, validated FastAPI CRUD endpoints,
  frontend API/types, responsive desktop sidebar and five-item mobile navigation.
  Planning availability preferences moved from Week to Settings.
- Deterministic recurrence uses Asia/Seoul dates and performs no background or LLM
  work. Opening or refreshing Today is the materialization trigger.
- Verification: 173 backend tests passed with the existing two upstream warnings;
  frontend lint and the production Vinext build passed. A separate local preview database
  verified manual create/complete and idempotent daily materialization through the
  same-origin frontend proxy. Desktop and 500px mobile captures verified the
  responsive Today layout; the mobile sidebar remains hidden and all five bottom
  navigation items fit without horizontal scrolling.

## 2026-09-11 - Local weekly recurrence, water progress and task inbox

- The user clarified that active recurring rules must also appear in Weekly Plan.
  Week now previews DAILY rules on all seven days and WEEKLY rules on selected
  weekdays as untimed recurring items; they do not occupy a calculated time slot.
- Today items whose title contains both the Korean words for water and drinking
  use a persisted four-step target. Each completion press records 500 ml, the
  fourth press completes 2 L, and pressing the completed item resets it to zero.
  Existing local water rows are converted to the new target without data loss.
- Reframed Tasks as an inbox for irregular, one-off work such as cleaning the
  refrigerator. An unfinished saved task can be added to Today once per date.
  Completion and reopening stay synchronized in both directions; deleting the
  Today occurrence preserves the saved task.
- Added nullable task linkage and persisted completion count/target to today_items,
  including a narrow additive SQLite compatibility upgrade for the immediately
  preceding local-only schema. Added the from-task API and responsive controls.
- Verification: 176 backend tests passed with the existing two upstream warnings;
  frontend lint and production Vinext build passed. The running isolated local
  preview confirmed that the pre-existing water item migrated to a 0/4 target.
  No commit, push, Sites source upload or deployment was performed.

## 2026-09-11 - Local Today ordering and weekly visibility

- The user requested six related local-only improvements and reiterated the
  accumulate-first deployment workflow. No commit, push, Sites source upload or
  deployment was performed.
- Added a persisted order_index to Today items and an all-items reorder endpoint.
  Existing SQLite rows receive their prior id order through the targeted additive
  compatibility upgrade. The Today UI now provides a mouse drag handle, applies
  an optimistic reorder and restores server order if saving fails.
- Today MANUAL and TASK occurrences now remain visible on their matching day in
  Weekly Plan for the whole current week, including prior days. RECURRING
  occurrences are omitted there because their rules
  are already previewed for every applicable day. A task-linked Today occurrence
  is also omitted when that task already has a timed plan on the same date.
- Added a focused weekly activity summary for Health, Real Estate Study and Job
  Search Preparation, showing planned and executed counts. Timed plan blocks,
  matching recurring rules and matching Today occurrences are counted without
  double-counting the current day. The desktop sidebar now
  uses aggregate weekly targets and executions instead of plan-row completion,
  which previously produced 0/0 whenever no timed plan rows existed.
- Tasks due today or within 14 days receive an amber D-day badge and card border;
  overdue tasks receive a stronger red warning. Tasks without a deadline are
  visually unchanged.
- Local logs confirmed the reported Planner failure was a 502 caused by a
  ValueError after the model call. Raw model output and personal requests are not
  logged, so the exact validation subtype was intentionally unavailable. The
  Agent now makes one bounded retry for incomplete model responses and one for a
  structured proposal rejected by deterministic validation, then fails safely as
  before. Automated tests cover both repair paths without paid API calls.
- Verification: 182 backend tests passed on Python 3.14.5 with the existing two
  upstream Starlette warnings. Frontend lint and the direct pnpm/Vinext production
  build passed. Local same-origin smoke returned the page and Today list with 200,
  confirmed order_index and weekly history, and persisted a no-op reorder with 200 against the
  isolated preview database. Windows visual automation failed twice during
  sandbox initialization, so this turn relied on compile, build and HTTP checks.

## 2026-09-12 - Local fixed-event proposals and selective approval

- The user requested six more changes while retaining the accumulate-locally,
  deploy-once-later workflow. No commit, push, Sites source upload or deployment
  was performed.
- PlanningAgent structured output now includes proposed fixed schedules. A new
  appointment, ceremony or meeting in the request is represented directly rather
  than replaced with an existing task. Exact user-supplied start times are kept;
  when duration/end is absent the Agent is instructed to state and use a two-hour
  assumption. Proposed events remain unsaved until approval.
- Pending reviews now support selecting individual new plans, moves/deletions and
  fixed schedules. Only selected items are revalidated and executed atomically;
  empty, duplicate or out-of-range selections fail without writes. The web review
  presents a checkbox for every proposal item and defaults to all selected.
- Sidebar weekly completion is now derived from the actual Weekly Plan dataset:
  timed plan rows, unmatched checklist occurrences and active recurring-rule
  occurrences. Task-inbox weekly_target_count values no longer drive this number.
  Fixed schedules are excluded because they currently have no completion state.
- The Today badge is beside the numeric date in Weekly Plan. Completed timed
  plans, checklist rows and recurring occurrences render after all unfinished
  work at the bottom of each day card.
- Settings includes an OpenAI API credit card linking to the official billing
  overview. It explicitly avoids fabricating an automatic balance: the normal
  project API key cannot retrieve remaining prepaid credit, while the official
  organization Costs API requires an Admin key and reports spend rather than the
  prepaid balance.
- Verification: 186 backend tests passed on Python 3.14.5 with the existing two
  upstream Starlette warnings. Frontend ESLint and the Vinext production build
  passed. Real paid model execution remains intentionally untested.

## 2026-09-12 - Local Agent diagnostics, Today schedules and recurrence start

- The user requested three more local-only improvements. No commit, push, Sites
  source upload, deployment or paid model invocation was performed.
- Local server history confirmed one intermittent Agent request ended as a generic
  ValueError and returned 502, while a later request succeeded after proposal
  repair. The old privacy-safe log retained no subtype, so the exact historical
  validation rule cannot be reconstructed.
- Agent failures now use safe stable categories for authentication, rate limits,
  timeout, connection, upstream rejection, incomplete/max-token responses,
  missing tool data, invalid tool arguments, round exhaustion and twice-invalid
  deterministic proposals. The API returns a specific code and Korean recovery
  message; the frontend keeps it in a visible Agent error card as well as a toast.
  Raw upstream bodies, model output, personal requests and credentials remain hidden.
  During mandatory data collection each round now exposes only the unread tools,
  preventing repeated reads from consuming the bounded round budget intermittently.
- Today now includes same-day fixed schedules alongside generated/manual plans in
  the `시간이 정해진 계획` section. This closes the gap where an approved fixed
  event appeared in Weekly Plan but not Today. Fixed schedules remain non-checkable
  because they have no completion state and do not consume personal planning minutes.
- Recurring tasks now have a start_date. DAILY and WEEKLY materialization and week
  previews ignore dates before it; weekly progress also counts only occurrences on
  or after the start. Existing SQLite/PostgreSQL recurring tables receive the column,
  with existing rows backfilled from created_at. New omitted start dates default to
  the current Asia/Seoul date.
- Verification: 192 backend tests passed with the existing two upstream Starlette
  warnings. Frontend ESLint and direct Vinext production build passed. The Sites
  Windows build wrapper still exits with a path error, so the documented direct
  project build was used. Local page and recurrence/plans/schedules API smoke checks
  returned 200 and confirmed start_date output. Windows visual automation exited
  twice during initialization; compile/build/HTTP checks remain the visual fallback.

## 2026-09-12 - Local UI simplification and timed-plan completion

- The user requested another local-only UI refinement. No commit, push, Sites
  source upload, deployment or paid model invocation was performed.
- The web review no longer shows the unallocated-count warning, while the backend
  retains unallocated proposal data for validation and compatibility. The Today
  planning-slack card and its calculated remaining-minute display were removed.
  Actual timed plans and deterministic availability constraints remain unchanged.
- Added a narrow plan-status API that accepts only PLANNED or COMPLETED. Today
  timed plan rows now provide an accessible circular completion checkbox, persist
  the state, support reopening, and refresh weekly ordering and progress. Fixed
  schedules remain non-checkable because they are appointments rather than plans.
- Weekly day cards use two columns at medium widths and seven only at extra-wide
  widths. Long titles are capped at two lines with full hover text; time labels do
  not wrap. Fixed-event edit/delete controls now occupy a separate footer row so
  they no longer squeeze or collide with titles.
- Verification: 194 backend tests passed on Python 3.14.5 with the existing two
  upstream Starlette warnings. Frontend ESLint and direct Vinext production build
  passed. The Sites Windows build wrapper still exits with a path error, so the
  direct project build was used as the documented portable fallback.

## 2026-09-12 - Local completed sections and fixed-schedule completion

- This entry supersedes the earlier limitation that fixed schedules are
  non-checkable. The user requested three additional local-only UI changes; the
  fourth numbered item was empty. No commit, push, Sites upload or deployment
  was performed.
- Today checklist rows are grouped deterministically: unfinished rows remain in
  the main section and completed rows move under a dedicated completed heading,
  retaining strike-through styling. Completed rows do not expose drag handles;
  reopening returns them to the unfinished group.
- Both saved plans and fixed schedules in Today's timed section now expose an
  accessible completion checkbox. Added a strict boolean schedule-status API and
  a persisted schedules.completed column. Existing SQLite and PostgreSQL tables
  gain the column with a false default; editing a schedule preserves its state.
- Completed fixed schedules render with the other completed Weekly Plan rows and
  contribute to the sidebar's weekly target and completed counts. Weekly cards
  no longer display the phrase `시간 미정`; they retain only useful source/status
  labels such as checklist, recurring and completed.
- Verification: 196 backend tests passed with the existing two upstream
  Starlette warnings. Frontend ESLint and the direct Vinext production build
  passed. Local page and schedules API smoke checks returned 200 and confirmed
  the compatibility-added completed field. The Sites Windows build wrapper and
  Windows visual automation still fail during sandbox/path initialization.

## 2026-09-12 - Local weekly weight tracking and BMI

- The user requested a more visibly separate Today completed area plus a new
  weekly body-weight workflow. No commit, push, Sites upload or deployment was
  performed.
- Today's completed checklist is now a separate muted card rather than a heading
  inside the active checklist card. Strike-through remains, completed rows omit
  drag handles, and reopening returns normal items to the active card.
- Added singleton body settings with the user's 176 cm height and durable weight
  records keyed by measurement date. Re-entering the same date updates its record.
  The API validates finite heights from above 50 through 250 cm and weights from
  20 through 400 kg. BMI is calculated deterministically in the UI as kg/m² and
  is presented as a reference number without medical categorization.
- Added a responsive Weight tab with the latest measurement, BMI, editable height,
  measurement form and an accessible Recharts line graph for the latest 16 records.
  Desktop sidebar and mobile bottom navigation both expose the new view.
- On Sundays, Today materialization creates one protected `몸무게 기록` prompt.
  Its title and check target navigate to Weight instead of manually completing it.
  Saving a record for that date completes the prompt; deleting the record through
  the service/API reopens it. No LLM call is involved.
- Verification: 201 backend tests passed with the existing two upstream Starlette
  warnings. Frontend ESLint and the direct Vinext production build passed. The
  build reports a non-blocking >500 kB chunk warning after adding Recharts. Local
  page, body settings, weight history and Today APIs returned 200 and confirmed
  the 176 cm default. The Sites Windows wrapper and visual automation still fail
  during local sandbox/path initialization.

## 2026-09-12 - Integrated deployment release candidate

- The user explicitly authorized publishing all accumulated local changes to
  GitHub main, the Render backend and the existing owner-private Sites project.
- Local test weight records were deleted through the application API and verified
  as an empty JSON list. The 176 cm body setting and all unrelated planning data
  were preserved. SQLite database files remain ignored and are not deployed.
- Release verification before publishing: 201 backend tests passed with two
  upstream Starlette warnings; frontend ESLint and the direct Vinext production
  build passed with one non-blocking chunk-size warning. Secret-pattern and
  whitespace checks passed.
- Deployment targets remain the existing Render service and existing private
  Sites project. This entry records authorization and the exact release candidate;
  terminal deployment status is verified through the hosting providers.

## 2026-09-13 - Render cold-start recovery

- Production Sites logs confirmed the reported iPhone Safari failure: the page
  issued eleven data requests concurrently while the free Render backend was
  asleep, and the Sites worker canceled those requests after about 90-97 seconds.
- Added a dedicated frontend /api/health proxy to the backend's public /health
  endpoint. Initial page loading and manual retry now probe health first with a
  12-second per-attempt timeout and 3-second retry interval for up to 3 minutes.
- While waiting, the responsive UI explicitly shows a server-preparation message.
  Application data is requested only after health returns status=ok.
- This is page-open readiness handling only. No timer, background monitor,
  external keep-alive, or other mechanism keeps the Render service awake.
- Frontend lint and production build passed. The production build includes
  /api/health; local proxy smoke returned health 200 and page 200.
- Deployment of this frontend-only update was explicitly requested; terminal
  Sites deployment status is verified outside this source record.
## 2026-09-13 - Local health and weekly diet tracking

- The user explicitly requested local development and review before any further
  GitHub push, Render deployment or Sites upload. This feature set remains local.
- Expanded the Weight navigation area into a responsive Health view with Diet and
  Weight tabs. Meals are recorded by date and BREAKFAST/LUNCH/DINNER/SNACK, with
  optional calories and protein. Records and summaries remain readable on mobile.
- Added durable meal_entries, food_nutrition and diet_reviews tables. Complete
  nutrition entered by the user is remembered by normalized food name; later
  matching entries auto-fill it. GPT-resolved values are also remembered. Editing
  or deleting a meal invalidates the stale weekly review.
- Added one explicit weekly diet-analysis action. It batches only unresolved meal
  nutrition with the current Monday-Sunday log, height and latest weight, then
  requests a strict structured Korean weight-loss review. Results separate good
  points, foods best avoided and foods recommended to reduce. Numeric totals and
  averages are calculated deterministically in Python; the API key stays backend-only.
- Sundays now materialize a protected `주간 식단 평가` Today prompt in addition to
  `몸무게 기록`. Both open Health; saving the diet review or Sunday weight record
  completes its matching prompt. A changed meal reopens the diet-review prompt.
- BMI remains calculated deterministically. The current BMI card now applies the
  Korean Society for the Study of Obesity adult bands: underweight below 18.5,
  normal 18.5-22.9, pre-obesity 23-24.9, class 1 obesity 25-29.9, class 2 obesity
  30-34.9 and class 3/high obesity from 35. The UI states this is not a diagnosis.
- Verification: 205 backend tests passed with the existing two upstream Starlette
  warnings. Frontend ESLint and the Vinext production build passed. The existing
  non-blocking >500 kB client chunk warning remains because Recharts is bundled.
## 2026-09-13 - Health feature deployment authorization

- After reviewing the local Health UI, the user explicitly authorized publishing
  this exact feature set to GitHub main, the existing Render backend service and
  the existing owner-private Sites project. Preserve the existing audience.
- Release verification immediately before publishing: 205 backend tests passed
  with two upstream Starlette warnings; frontend ESLint and Vinext production
  build passed with the existing non-blocking client chunk-size warning. HTTP
  smoke checks returned 200 for the page, health and all new diet endpoints.
## 2026-09-13 - Local weekly diet checkbox fix

- The user reported that the Sunday `주간 식단 평가` Today checkbox navigated to
  Health instead of completing the item. The shared health-prompt branch caused it.
- Locally changed only the checkbox behavior: the diet-review circle now uses the
  normal persisted complete/reopen action, while its title still opens Health.
  The `몸무게 기록` circle continues to open the weight-entry workflow as before.
- No commit, push or deployment was performed. Frontend ESLint, Vinext production
  build and Git whitespace validation passed; the existing chunk warning remains.
## 2026-09-13 - Weekly diet checkbox deployment authorization

- After reviewing the local checkbox fix, the user explicitly authorized its
  deployment to GitHub main and the existing owner-private Sites project.
- The release changes only Today-view click routing plus documentation; no backend
  schema, API, database data or OpenAI behavior changed. Frontend ESLint and Vinext
  production build passed before authorization with the existing chunk warning.

## 2026-10-01 - Monthly recurrence, task start date, contextual diet review

- The user requested monthly recurring tasks, task start dates, and a diet GPT
  review that accounts for recorded meal portions and body measurements. The user
  then authorized a Git commit and production deployment, with the explicit
  requirement that existing production data must not be lost.
- Monthly occurrences use the recurrence start day, clamping days 29-31 to the
  final day of shorter months. Task start dates are stored and exposed through
  the API and responsive task form, and planning rejects assignments before the
  start date. Existing tasks without a start date remain valid.
- Diet review instructions now include the latest applicable weight and actual
  recorded portions, distinguish missing meal dates, and avoid unsupported
  claims such as calling a small amount of rice a carbohydrate-heavy day.
- SQLite and PostgreSQL migrations add the task column and expand the recurrence
  constraint while retaining existing rows. The SQLite path preserves dependent
  Today rows and autoincrement behavior. Migration tests cover existing data.
- Verification before deployment: 211 backend tests, frontend TypeScript and
  ESLint, and direct Vinext production build passed. The existing client chunk
  warning remains; no paid GPT review was invoked.
- Before deployment, created Neon child branch
  `backup-before-2026-10-01-release` from the `planner` project's production
  branch with data and schema at the current point in time and auto-delete Never.
  Its branch ID is `br-shiny-hall-axo9h3a6`. A read-only query on the backup
  confirmed 9 tasks, 11 recurring tasks, 114 Today items, 37 meal entries,
  6 weight records and 0 plans. The branch is isolated from production writes.
- Source changes were committed and pushed to GitHub main. The existing
  owner-private Sites project was updated while preserving its audience.
- Deployment completed after the owner selected the Render account containing
  `personal-planning-agent-api-64ij`. GitHub main contains commit `afaf7e4`.
  The Render service did not automatically deploy that push; a manual latest
  commit deployment of `afaf7e4` succeeded and became Live. Health returned 200,
  and the deployed OpenAPI contains start_date and MONTHLY.
- The existing owner-private Sites project deployed frontend source commit
  `99819b4` as version 6. Its deployment succeeded at the original URL. The
  refreshed UI exposes the task start-date field and monthly recurrence choice;
  existing task data loaded without a write.
- A read-only query after deployment confirmed the production PostgreSQL task
  start-date column, monthly recurrence CHECK, and unchanged counts of 9 tasks,
  11 recurring tasks, 114 Today items, 37 meal entries and 6 weight records.
  The permanent pre-release Neon child branch remains available for recovery.
- No live paid GPT diet review was invoked. The local Sites source clone used
  for publishing remains at `.sites-release-source/` because workspace policy
  rejected its recursive removal; it is untracked and not part of the release.

## 2026-10-01 - Local save latency optimization

- The user clarified that the recurring delay occurs after save and other
  buttons, and does not want a paid hosting plan or cold-start optimization.
- Frontend mutations had awaited a full 14-resource reload before completing.
  Successful task, schedule, Today, plan, body and preference writes now use
  their API responses to update local state. Cross-view data reloads are
  limited to affected resources and run in the background where appropriate.
  Initial page loading remains unchanged.
- Local UI smoke on an isolated temporary SQLite database confirmed that
  creating a task and toggling a Today item each issued only its mutation
  request, with immediate visible updates. No production data was touched.
- Frontend TypeScript, ESLint, Vinext production build and Git whitespace
  checks passed. The existing non-blocking client chunk-size warning remains.
- The user reviewed the local result and authorized production deployment on
  October 1. This release changes frontend behavior only; no backend schema,
  migration or production data writes are needed. Production latency after
  deployment remains to be measured.
- The optimized frontend was committed to GitHub main as `d83f771` and pushed.
  The corresponding Sites source commit is `b0f06c8`.
- Sites version 7 was saved from the tested Vinext build and published to the
  existing owner-private project. Deployment `appgdep_6abdf0314fa881918dd58305a3619be2`
  succeeded at the original production URL. Site access remained owner-only.
- A fresh browser tab reached the deployed page and loaded existing production
  task data after the free Render backend woke. No production records were
  created, changed or deleted during deployment verification. The Render
  backend was not redeployed for this frontend-only release.
- The first backend `/health` check timed out at 25 seconds during wake-up;
  the frontend subsequently loaded. Button-save latency in production still
  needs user observation after the new client bundle is refreshed.

## 2026-10-02 - Local weekly workout split

- The user requested weekly gym sessions in Health with AI-chosen strength focus.
  Local only: no commit, push, Render or Sites deployment until the user orders it.
- Added workout_settings (default Mon/Wed/Fri/Sun, strength 30 + cardio 30 min),
  workout_weeks (one generation marker plus AI summary per week) and
  workout_sessions (one per date). New tables only; existing data is untouched.
- Opening the current week deterministically creates its sessions once; deleted
  sessions are not regenerated. Sessions move only to free days in the same
  Monday-Sunday week. Settings changes apply to weeks generated afterwards.
- Muscle groups: LEGS, BACK, CHEST, SHOULDERS, ARMS, CORE, FULL_BODY (max two per
  session). An explicit `AI로 부위 짜기` action sends the current week plus 8 weeks
  of history, height and latest weight to gpt (strict schema). Only unfinished,
  non-manual sessions are assigned; the backend rejects any mismatched session set.
  Hand-picked groups become MANUAL and are kept as context for later AI runs.
- Health has a new default 운동 tab. Today shows `오늘의 운동` with completion,
  Weekly Plan shows sessions per day, and 헬스 goal and sidebar progress count them.
- The weekly diet GPT review payload now includes the week's workouts
  (focus, minutes, completed) and its instructions consider training.
- Verification: 211 backend tests passed (6 new) with the two existing upstream
  warnings; frontend tsc and ESLint passed. Browser check confirmed generation,
  muscle selection, day move persistence and 375px layout without horizontal
  scroll. No paid OpenAI call was made; real workout-AI output is untested.
- The user authorized deployment on October 2. The commit was rebased onto
  upstream `fd33320` (monthly repeats, mutation-response UI updates, diet-review
  context) and pushed to GitHub main as `d25cef7`; 217 backend tests, tsc,
  ESLint and the Vinext production build passed on the merged code.
- Render did not auto-deploy the push. A manual latest-commit deploy of
  `d25cef7` on `personal-planning-agent-api-64ij` succeeded; production health
  returned 200 and OpenAPI lists the workout-settings and workouts endpoints.
  New tables are created on startup; no production records were written.
- Sites frontend publishing is pending: this Claude Code session has no Sites
  publishing tool, so the owner must publish `frontend/` from GitHub main.

## 2026-10-02 - Cloudflare Workers mirror of the frontend

- The user requested a second, owner-only frontend deployment on Cloudflare
  Workers (free plan) alongside ChatGPT Sites, protected by Cloudflare Access.
- Pre-check: the browser only calls the same-origin `/api` proxy routes, which
  read BACKEND_API_URL and APP_INTERNAL_TOKEN from process.env at runtime; the
  build output contains neither the token nor the backend URL; `chatgpt-auth.ts`
  is not imported anywhere; the Sites plugin mock login is dev-server only; the
  build has no D1/R2/KV bindings. Backend CORS and the token were left unchanged.
- Added `frontend/scripts/deploy-cloudflare.mjs` (`npm run deploy:cloudflare`,
  `--skip-build`, `--dry-run`). It reuses the Sites build, leaves
  `dist/server/wrangler.json` untouched and writes a sibling
  `wrangler.cloudflare.json` with name `personal-planning-agent`,
  `workers_dev=true`, `preview_urls=false` and `vars.BACKEND_API_URL` from
  CF_BACKEND_API_URL (https origin only). It refuses builds whose vars contain
  APP_INTERNAL_TOKEN or OPENAI_API_KEY. Sites config and scripts are unchanged.
- Dry run: 1.3 MB upload, 394 KiB gzip, only the BACKEND_API_URL binding.
  ESLint, tsc and 217 backend tests passed. README documents the procedure and
  the known Windows/wrangler pitfalls.
- Order enforced: deploy without token -> Access (All traffic, Cloudflare
  account policy) -> verified `/`, `/api/health`, `/api/tasks` and
  `/api/body/workouts/week` all return 302 to `*.cloudflareaccess.com` without
  login -> only then the existing token was added via `wrangler secret put`.
  A first 401 was caused by the secret not yet being set, not a value mismatch.
- Live at https://personal-planning-agent.team621.workers.dev (workers.dev
  subdomain `team621`, Cloudflare account dlxoalal@gmail.com). The owner
  confirmed the page loads the same data as Sites after Access login. The
  Sites deployment and Render backend were not changed.

## 2026-10-08 - Weekly Plan retroactive completion

- The user asked to mark previous days' items complete from Weekly Plan and
  authorized immediate deployment.
- Every Weekly Plan row (timed plans, workouts, fixed schedules, checklist items
  and recurring occurrences) now shows a completion checkbox using the existing
  status APIs; completed rows keep the muted bottom-of-card rendering.
- `list_week_today_items` now materializes recurring rows for every elapsed day
  of the current week (Monday through today), so a day whose Today view was
  never opened can still be checked retroactively. Future days remain virtual
  previews without a checkbox. Weekly targets are unchanged because they were
  already derived from rules; completed counts now include retroactive checks.
- Verification: 218 backend tests passed (1 new), frontend tsc, ESLint and the
  Vinext production build passed. Local browser smoke confirmed Mon-Thu rows
  got checkboxes, Fri-Sun did not, a Monday check persisted as COMPLETED, and
  the 375px layout had no horizontal scroll. The temporary local rule and its
  rows were deleted afterwards.
- Deployment: pushed GitHub main `9074276`; Cloudflare Worker redeployed
  (version `e6493d76`, secret retained, unauthenticated requests still 302 to
  Access); Render `personal-planning-agent-api-64ij` manual deploy of
  `9074276` succeeded and is Live with `/health` 200. The ChatGPT Sites
  frontend still needs the owner's Codex publish from GitHub main.

## 2026-10-11 - Daily protein target in the diet log

- The user set a personal target of 160 g protein per day for weight loss with
  strength training and asked for a daily check in Health > Diet plus deployment.
- Added `daily_protein_target_g` to the singleton body settings (default 160,
  0-500). Existing SQLite and PostgreSQL tables receive the column with the 160
  default through the startup compatibility upgrade; a legacy-table test covers
  it. The settings API now returns and replaces both height and target.
- The Diet tab shows today's protein against the target with a progress bar and
  remaining grams, a per-day protein bar above each day's meals, and an editable
  target card. The weekly diet GPT payload and instructions include the target
  so the review names recorded days that fell short without inventing intake.
- Verification: 219 backend tests passed (2 new), frontend tsc, ESLint and the
  Vinext production build passed. Local browser smoke confirmed the migrated
  default, today's 62/160 display, target save to 150 and the 375px layout;
  the temporary local meal and target change were reverted.
- Deployment order: GitHub main `68011db`; the Worker was briefly redeployed
  before the backend and rolled back to `e6493d76` to avoid a mismatched UI,
  then Render `personal-planning-agent-api-64ij` manual deploy of `68011db`
  went live (OpenAPI and `/api/body/settings` return the field with 160 from
  the production database); the Worker was then redeployed as `a77efa83` with
  the secret retained and unauthenticated requests still 302 to Access. The
  ChatGPT Sites frontend still needs the owner's Codex publish from main.

## 2026-10-11 - Diet review rewritten as a coaching plan

- The user found the weekly GPT diet review generic (no real recommendations,
  strengths or weaknesses) and asked for every proposed fix plus a stronger model.
- Diagnosis: the previous instructions were mostly prohibitions, the output
  shape only allowed food lists, there was no calorie reference point, and the
  review ran on gpt-5-nano at low reasoning.
- Added `daily_calorie_target_kcal` to body settings (default 1800, 0-10000)
  beside the protein target; both are editable in the Diet tab's 하루 목표 card.
  Existing SQLite/PostgreSQL rows gain the column with the default.
- The analysis payload now carries deterministic per-day totals (meals logged,
  calories, protein, unresolved entries) so the model never recomputes sums.
  The instructions were rewritten as a direct coach brief: judge each logged day
  against the user's targets, name the single biggest issue with evidence, give
  two or three concrete next-week swaps tied to logged foods, cite good points
  with evidence, and only list avoid/limit foods that appeared in the log.
  Incomplete days are still treated as unknown, not fasting.
- `DietAnalysis` gained `biggest_issue` and `next_week_actions`; `diet_reviews`
  gained matching nullable columns (additive). Older stored reviews render with
  those sections omitted.
- The Diet tab now shows weekly numbers computed in the browser (logged days,
  protein-target days, average protein and calories vs targets), the biggest
  issue, a numbered next-week action list, and the three existing lists.
- The review now uses gpt-5-mini with medium reasoning and a 4000-token ceiling;
  OPENAI_DIET_MODEL overrides it. The planner still uses OPENAI_MODEL.
- Verification: 219 backend tests passed, frontend tsc, ESLint and Vinext build
  passed. A seeded fake review on the local SQLite confirmed the layout at
  desktop and 375px; the seeded meals and review were removed afterwards.
  No paid call was made locally; the first real gpt-5-mini review is pending.
- Deployment: GitHub main `66e34e9`; Render `personal-planning-agent-api-64ij`
  manual deploy succeeded and is Live (production settings return the 1800 kcal
  default; the existing week-of-10-05 review row survived the column add);
  Worker redeployed as `93f4d28c` with the secret retained. Sites still needs
  the owner's Codex publish.

## 2026-10-18 - Diet review output-budget fix

- The user reported that the weekly diet review failed in production after the
  coaching rewrite. Render logs were unavailable (session expired), so the
  failure was reproduced locally against the real API with synthetic data.
- A realistic week (27 meals, 7 unresolved) at medium reasoning produced 4,184
  output tokens and took 43 s, exceeding the 4,000-token ceiling; the Responses
  call then returned incomplete, raised ValueError and surfaced as a 502
  "internal validation" error. The strict schema's `default` keyword was
  checked as a suspect and found to be accepted by the API.
- Fix: low reasoning with an 8,000-token ceiling (same week completed in 28 s
  with equally concrete issue/action output), plus `strict_schema()` that
  strips `default` keywords and requires every property. Model stays
  gpt-5-mini. Three paid verification calls were made with synthetic data only.
- Verification: 220 backend tests passed (1 new schema test). No frontend
  change, so the Cloudflare Worker was not redeployed.
- Deployment: GitHub main `7b8989e`; Render `personal-planning-agent-api-64ij`
  manual deploy succeeded and is Live with `/health` 200. A real production
  review run by the owner is still pending confirmation.

## 2026-10-18 - Gratitude journal

- The user asked for a gratitude journal with a list view, developed locally
  first, then refined (no badge, Today ordering) and deployed.
- Added `gratitude_entries` (entry_date, content up to 2000 chars, timestamps)
  with list/create/update/delete APIs under `/api/gratitude`; entries default
  to the current Asia/Seoul date and list newest first. New table only.
- New 감사일기 view: write form (date capped at today) and a paged list, 10 per
  page, rendered as date | content rows with inline edit and guarded delete.
  Desktop adds a 관리 column; mobile stacks the actions under the row.
- Today now orders 오늘의 운동 -> 감사일기 -> quick entry -> 오늘 체크리스트 ->
  timed plans. The Today 감사일기 card lists today's entries, saves a one-line
  entry on Enter and links to the full view. A protected daily "감사일기 쓰기"
  checklist prompt (no rule row) is materialized each day and mirrors whether
  an entry exists for that date, including edits that move the date and
  deletes. Its circle and title open the journal rather than toggling.
- The sidebar weekly completion count now ignores protected prompts
  (recurrence_id null) because they never contributed to the target.
- Removed the stale `nav[aria-label="주요 메뉴"] { grid-template-columns:
  repeat(5, ...) !important }` rule from globals.css; it had been forcing the
  6th item onto a second row and would have done the same to the 7th. Mobile
  labels shorten to 주간 / 감사 so seven items fit at 375px.
- Tests: a module flag `DAILY_GRATITUDE_PROMPT` lets conftest disable the
  daily prompt for the many Today-list tests that assert exact contents; the
  gratitude tests re-enable it. 223 backend tests passed; tsc, ESLint and the
  Vinext build passed. Local browser smoke covered save/list/paging, the Today
  quick entry, prompt completion and the 375px layout; all local test entries
  were deleted afterwards. The Next dev server needed a restart to pick up
  the globals.css change (stale CSS chunk); production builds are unaffected.
- Deployment: GitHub main `5efdd99`; Render `personal-planning-agent-api-64ij`
  manual deploy succeeded and is Live (production `/api/gratitude` returns []
  and today's prompt row exists); Worker redeployed as `390dd445` with the
  secret retained and unauthenticated requests still 302 to Access. The
  ChatGPT Sites frontend still needs the owner's Codex publish from main.

## 2026-10-21 - Pastel "diary" restyle, polaroid photos and D-day card

- The user supplied reference screenshots of a pink/navy pastel diary UI and
  asked to restyle without changing behavior, then approved two additions
  (photo polaroid, D-day card) and declined a habit heatmap, theme picker,
  dark mode and mascot/character gallery. Local only; no commit or deploy yet.
- Restyle: every hard-coded green hex in `frontend/components/planner/*` was
  remapped to a pink/lavender/navy palette; `globals.css` tokens, radius and
  fonts changed (Jua display headings, Noto Sans KR body, loaded through a
  Google Fonts `@import`). `planner-app.tsx` replaced the shadcn sidebar with
  a top app bar, rainbow rule, one white main card (spiral-ring decoration,
  "view name + date" header) and a right-hand pink navigation card with the
  weekly completion card beneath. Buttons are pills, checkboxes are navy
  squares, inputs white. Per-view headings became subtitles; Settings uses
  dashed setting rows and habit-style recurring cards; Week/Health use pastel
  stat tiles. Mobile keeps the seven-item bottom navigation.
- Photos: new `photos` table (caption, order_index, inline data-URL
  `image_data`, timestamps) and `/api/photos` list/create/reorder/caption/
  delete. Input accepts only base64 jpeg/png/webp data URLs up to 600,000
  chars; the service caps storage at 10 photos and validates reorders.
  Images are stored in the database because the free Render service has no
  persistent disk. The browser downsizes uploads to a 900 px JPEG before
  sending. Settings has a "내 사진" grid (upload, caption, reorder, delete);
  the right rail shows a polaroid that rotates every 8 s with dots.
- D-day card: right rail list of up to five upcoming items derived from
  existing data only (unfinished tasks with due dates, future fixed
  schedules). Both rail cards are desktop-only because the rail is hidden
  below the md breakpoint.
- Verification: 225 backend tests passed (2 new in test_photos.py); frontend
  tsc and ESLint passed. Local browser smoke covered the restyled Today,
  Tasks, Week, Health and Settings views at 1400 px and 375 px, plus photo
  upload via the API, caption edit, reorder and delete through the UI; the
  temporary photos and task were deleted afterwards.
- Deployment (2026-10-21): GitHub main `9db9406`; Render
  `personal-planning-agent-api-64ij` manual deploy of `9db9406` is Live
  (`/health` 200, OpenAPI lists `/api/photos` and `/api/photos/reorder`,
  direct unauthenticated `/api/photos` returns 401); Cloudflare Worker
  redeployed as `ccc8e453` with the APP_INTERNAL_TOKEN secret retained and
  `/`, `/api/health`, `/api/photos` still 302 to Access without login. The
  ChatGPT Sites frontend still needs the owner's Codex publish from main.

## 2026-11-10 - Render wake-up through the browser

- Since 2026-11-08 the owner repeatedly saw "서버를 준비하지 못했습니다" after the
  3-minute health wait, even though the Render free service was healthy. On
  2026-11-08 the instance also failed to wake for 24 h until a manual
  "Deploy latest commit" on `personal-planning-agent-api-64ij` (086e99e, same
  backend code) restored it.
- Diagnosis from Render, Cloudflare Access and Workers logs: while the free
  instance sleeps, every `/api/health` relayed by the Worker returns in ~15 ms
  with upstream status 429 (Render `x-render-routing: hibernate-rate-limited`
  behaviour, also reported by other projects for proxied or cron traffic) and
  the instance is never started; no request reaches Render. Direct requests
  from the owner's PC wake it in 46-52 s of boot plus 12-17 s scheduling.
  A controlled test with 12-second-aborted direct requests also woke it, so
  the client timeout was not the cause; Access sessions were valid.
- Fix: `/api/health` now answers 503 `{status:"starting", upstream, routing,
  wake_url}` for any non-OK or unreachable upstream, logging the upstream
  status for Workers observability. `wake_url` is the public https backend
  `/health`. The browser readiness loop pings that URL once per 30 s with
  `mode: "no-cors"` (opaque response ignored) so the wake-up request comes from
  the user's own IP, while `/api/health` keeps polling through the Worker.
  /health is unauthenticated; /api routes keep the server-side token.
- Verification: frontend tsc, ESLint and the Vinext production build passed on
  Node 26.13 / pnpm 11.19 (installed on this PC for the release). Cloudflare
  deploy dry run passed with only the BACKEND_API_URL binding.
- Deployment (2026-11-10): the owner ran `node scripts/deploy-cloudflare.mjs
  --skip-build` from this PC after `wrangler login`; the Worker is live as
  version `afaaf5cf` with the APP_INTERNAL_TOKEN secret retained and `/`,
  `/api/health`, `/api/tasks` still 302 to Access without login. GitHub main
  carries the fix commit `136ece2`. The Render backend code is unchanged (the
  owner also triggered a manual Render redeploy of 086e99e, which went Live).
  The ChatGPT Sites frontend still needs the owner's Codex publish from main.
  Final confirmation: open the app after the free instance has slept 15 min
  and verify it loads within about two minutes.

## 2026-12-03 - Local household ledger draft

- The owner asked for a daily household ledger like the gratitude journal, with
  its own page, because savings feel smaller than expected. Requested fields:
  where the money went, amount, expense or income, and for expenses how
  necessary the spending was. It must appear only from 2026-12-25 (payday).
  Local draft only: no commit, push, Render or Worker deployment yet.
- Backend: new `ledger_entries` table (entry_date, entry_type EXPENSE/INCOME,
  place, whole-won integer amount 1..1,000,000,000, necessity ESSENTIAL/
  FLEXIBLE/AVOIDABLE for expenses and NULL for income). APIs: `GET
  /api/ledger/settings` ({start_date, active}), `GET/POST /api/ledger`,
  `PUT/DELETE /api/ledger/{id}` and `PUT /api/ledger/today/status`
  ({completed}). New table only; existing data is untouched.
- A protected daily "가계부 쓰기" Today prompt is materialized from the start
  date. Unlike the gratitude prompt it is never completed by saving entries:
  only the ledger page's "작성 완료" (the status endpoint) completes or reopens
  it, so a no-spend day can be closed too. The start date defaults to
  2026-12-25 and can be moved with the optional `LEDGER_START_DATE` environment
  variable (ISO date); an invalid value falls back to the default.
- Frontend: new 가계부 view (form with 지출/수입 toggle, 사용처, amount with
  thousands separators, three necessity choices that start unselected; today's
  "작성 완료" card; pay-cycle summary from the 25th to the 24th with income,
  expense, remaining money and a necessity breakdown; records grouped by day
  with edit and guarded delete). The Today checklist's ledger check and title
  open that page. The navigation entry is hidden until the backend reports
  `active`, and a backend without the ledger API leaves the page working.
  The mobile bottom navigation sizes its columns from the visible item count
  (eight items fit at 375 px).
- Assumptions to confirm with the owner: pay cycle fixed to the 25th in
  `ledger-view.tsx` (PAY_DAY), three necessity labels (꼭 필요 / 줄일 수 있음 /
  안 써도 됐음), no memo or category field, completion only for today.
- Verification: 231 backend tests passed on Python 3.12 (6 new in
  test_ledger.py; conftest disables the ledger prompt for older Today tests);
  frontend tsc, ESLint and the Vinext production build passed. Local browser
  smoke on a throwaway SQLite database with `LEDGER_START_DATE=2026-12-01`
  covered check-to-page navigation, adding an entry, "작성 완료" reflected in
  Today, and 1400/1024/375 px layouts without horizontal scroll. With the real
  default date the same build showed no ledger tab or prompt on 2026-12-03.
- Deployment order when approved: Render backend first, then the Cloudflare
  Worker, because the new page needs the ledger API.

## 2026-12-03 - Local draft: savings type, gratitude checklist fix, daily meal log

- Follow-up to the ledger draft, still local only (no commit, push or deploy).
- Ledger: added a third entry type `SAVING` (저축·투자) beside EXPENSE and
  INCOME. It never carries a necessity level. The page has a three-way type
  toggle, a fourth summary tile and a saving rate; "남은 돈" is now income
  minus expenses minus savings. The table CHECK was widened before any
  deployment, so no migration is needed (local preview databases were rebuilt).
- Gratitude journal report ("sometimes does not work"): reproduced locally.
  Saving an entry completed the day's "감사일기 쓰기" prompt in the backend, but
  the frontend never reloaded the checklist, so the check stayed empty until a
  page reload (meal saves already reloaded it; gratitude saves did not).
  Add, edit and delete now refresh today and week items. A second cause was
  fixed at the same time: a tab left open overnight kept yesterday's checklist
  and form dates, so returning to the tab on a new Asia/Seoul day now reloads
  the data and remounts the views (visibilitychange/focus only, no timer).
- Daily meal log: a protected "식단 기록" Today prompt is materialized every day
  (`DAILY_DIET_PROMPT`, disabled in conftest for older Today tests). Like the
  ledger it is completed only explicitly: its check and title open Health >
  식단, where a "기록 완료" card calls `PUT /api/body/meals/today/status`
  ({completed}). The Sunday "주간 식단 평가" prompt is unchanged. The shared
  request model is `TodayPromptStatusUpdate`.
- Verification: 234 backend tests passed (3 new in test_diet_prompt.py, ledger
  tests extended for SAVING); frontend tsc, ESLint and the Vinext production
  build passed. Local browser smoke confirmed the gratitude check updates right
  after saving, the meal-log check opens the diet tab and "기록 완료" reaches
  Today, a saving entry updates the tiles and day totals, and the 375 px layout
  has no horizontal scroll.
- Open choices for the owner: explicit completion for the meal log (versus
  auto-completing on the first meal), and savings subtracted from "남은 돈".

## 2026-12-04 - Ledger, daily meal log and gratitude fix: release candidate

- The owner reviewed the local draft and asked to prepare it for deployment
  as it is. This entry records the release candidate; nothing is deployed yet.
- README documents the three protected daily prompts, the ledger fields, the
  pay-cycle summary, `LEDGER_START_DATE` and the new endpoints;
  `backend/.env.example` lists the optional variable.
- Release verification: 234 backend tests passed on Python 3.12; frontend tsc,
  ESLint and the Vinext production build passed; `deploy-cloudflare.mjs
  --skip-build --dry-run` passed with only the BACKEND_API_URL binding
  (1354 KiB upload, 400 KiB gzip); wrangler is still logged in on this PC.
  Secret-pattern scan of the change found nothing.
- Production impact: one new table (`ledger_entries`, created on startup) and
  new Today rows; no ALTER on existing tables and no change to existing rows.
  From the backend deploy on, a "식단 기록" prompt appears every day; the ledger
  tab and "가계부 쓰기" stay hidden until 2026-12-25 with no further deploy.
  Weekly Plan does not list protected prompts, so past days gain no visible rows.
- Deployment order: push main, deploy Render `personal-planning-agent-api-64ij`
  first (manual "Deploy latest commit" if it does not start by itself), confirm
  `/health` and `/api/ledger/settings` in OpenAPI, then run the Worker deploy.
  The old frontend tolerates the new backend and the new frontend tolerates an
  old backend (the ledger fetch failure is ignored), so a brief mismatch is safe.

## 2026-12-10 - Local draft: payday assets, ledger charts and Mounjaro schedule

- State found at the start: the Render backend runs `f04bbc0` (Live since
  2026-12-04), but the Cloudflare Worker is still version `afaaf5cf` from
  2026-11-10 because the Worker deploy command was never run for that release.
  The ledger page, the diet "기록 완료" card and the gratitude fix are therefore
  not visible in production yet; the next Worker deploy ships them together
  with this work. This entry is a local draft: no commit, push or deploy.
- Request 1: a field in the ledger to write total assets on each 25th (payday),
  and a button that shows graphs. Added `asset_snapshots` (one whole-won total
  per date, up to 1 trillion) with `GET/PUT /api/ledger/assets` and
  `DELETE /api/ledger/assets/{id}`; the same date is replaced and future dates
  are refused. The ledger summary has a "월급날 자산" field for the first day of
  the cycle being shown, with the change from the previous record. A protected
  "자산 기록" Today prompt appears on the 25th once the ledger has started and
  completes when that day's total is saved. "그래프로 보기" opens an asset line
  chart and a bar chart of income, expenses and savings for the last six pay
  cycles (the second chart was added as a reasonable reading of "graph view").
- Request 2: a Mounjaro schedule above the weight chart, with the next day two
  weeks after the latest injection and a one-week postponement that also moves
  later days. Added `injection_records` and the singleton `injection_plan`
  (stored next day once postponed). APIs: `GET/POST /api/body/injections`,
  `POST /api/body/injections/shift` ({weeks: 1 | -1}) and
  `DELETE /api/body/injections/{id}`, each returning the whole state (records
  with gap days, next day, postponed weeks, three upcoming days). Recording a
  new latest injection restarts the count and clears postponements; an older
  backfilled record keeps the plan; at most 26 weeks of postponement.
- A protected "마운자로 맞는 날" Today prompt is materialized only for the
  current day when the plan is due or overdue. Recording completes it,
  postponing removes it, and removing a record reopens or deletes it.
- Frontend: `ledger-utils.ts` (shared pay-cycle helpers), `ledger-charts.tsx`,
  `injection-card.tsx`; `ledger-view.tsx` gained the asset field and the chart
  toggle; Today routes the two new prompts to the ledger and to Health > 몸무게.
- Verification: 243 backend tests passed (6 in test_injections.py, 3 asset
  tests in test_ledger.py); frontend tsc, ESLint and the Vinext production
  build passed. Local browser smoke on the throwaway preview database covered
  the due-day prompt opening the weight tab, postpone and undo (prompt removed
  and restored), recording today (next day two weeks later, prompt completed),
  editing a payday total with its difference, both charts, and 375 px layouts
  without horizontal scroll.
- Assumptions to confirm: the asset field is tied to the 25th of the cycle on
  screen; the reminder keeps showing after the planned day until handled; the
  medicine name is fixed text; injection days are not drawn on the weight chart.
- Follow-up the same day: the owner asked to see the injection days on the
  weight chart. The chart's horizontal axis is now real time (numeric
  timestamps with a time scale) instead of record order, so days without a
  weigh-in have a position. Each injection since the first weight shown is a
  dashed purple vertical line with a ▼ marker, the axis stretches to include an
  injection later than the last weigh-in, and a caption above the chart lists
  the marked days. Sample weights were added to the throwaway preview database
  only. tsc, ESLint and the production build passed; the preview showed three
  markers for the three sample injections.
- The owner then asked to drop the caption listing the marked days and show
  the day on hover instead. Each injection line now carries a ▼ whose whole
  line is a hover (and tap) target that shows "11월 26일 (목) 마운자로" in a
  bubble kept inside the chart width; the caption was removed.

## 2026-12-10 - Assets, charts and Mounjaro schedule: release candidate

- The owner asked to prepare this draft for deployment together with the
  2026-12-04 release whose Worker deploy never ran. Nothing is deployed yet.
- Release verification: 243 backend tests passed on Python 3.12; frontend tsc,
  ESLint and the Vinext production build passed; `deploy-cloudflare.mjs
  --skip-build --dry-run` passed with only the BACKEND_API_URL binding
  (1400 KiB upload, 412 KiB gzip); wrangler is still logged in on this PC; the
  secret-pattern scan of the change found nothing.
- Production impact: three new tables created on startup (`asset_snapshots`,
  `injection_records`, `injection_plan`); no ALTER and no change to existing
  rows. The "자산 기록" prompt needs the ledger to be open (from 2026-12-25) and
  the "마운자로 맞는 날" prompt needs at least one recorded injection, so
  neither appears by itself after the deploy.
- Deployment order: push main, deploy Render `personal-planning-agent-api-64ij`
  (manual "Deploy latest commit"), confirm `/api/ledger/assets` and
  `/api/body/injections` in OpenAPI, then the owner runs the Worker deploy from
  PowerShell. That single Worker deploy also ships the ledger page, the diet
  "기록 완료" card and the gratitude fix from the earlier release.
- Deployment (2026-12-10): GitHub main `170542f`. Render did not start by
  itself; a manual "Deploy latest commit" on `personal-planning-agent-api-64ij`
  went Live at 19:02 KST (`/health` 200, OpenAPI lists the asset and injection
  endpoints, 50 `/api` paths, unauthenticated calls return 401). The owner then
  ran the Worker deploy from PowerShell: version `3c22298b` is live with the
  APP_INTERNAL_TOKEN secret retained and `/`, `/api/health`,
  `/api/ledger/assets`, `/api/body/injections` still 302 to Access without
  login. This Worker version is also the first to carry the 2026-12-04 release
  (ledger page, diet "기록 완료" card, gratitude checklist fix). The ChatGPT
  Sites frontend still needs the owner's Codex publish from main. Not yet
  confirmed by the owner in the live app.

- The owner confirmed the release in the live app on 2026-12-10.

## 2026-12-13 - Local draft: resisted purchases and the yearly piggy bank

- Request: also record things the owner wanted to buy but held back from, and
  show a yearly goal against progress as "xx / xxx" like a piggy bank, with
  effects. Local draft only: no commit, push or deploy.
- Backend: `ledger_entries.entry_type` gained `RESISTED` (no necessity level).
  The type CHECK is now named `ck_ledger_entries_entry_type`; because the
  table already exists in production with the three-value CHECK, startup runs
  `_migrate_ledger_entry_types`: PostgreSQL drops the old constraint by its
  reflected name and adds the named one, SQLite rebuilds the table from the
  current definition keeping rows, ids, the autoincrement counter and the date
  index. It does nothing once the CHECK mentions RESISTED. New singleton
  `ledger_goal` (target 1..1 trillion won) with `GET/PUT /api/ledger/goal`,
  which returns `{target_amount | null, period_start, period_end}`.
- The goal year runs from the ledger start day to the day before its next
  anniversary (2026-12-25 to 2027-12-24 by default, twelve pay cycles), and
  the first year is returned before the ledger opens (`ledger_goal_period`).
  A new year starts from zero with the same target.
- Frontend: fourth type "절제" in the ledger form (labels 사고 싶었던 것 / 참은
  금액, button "저금통에 넣기"; the toggle shows short names because four
  choices share a narrow column). Resisted amounts are excluded from income,
  expense, savings, "남은 돈" and the flow chart; the cycle summary shows a
  "참은 소비 n번" row when there is one. New `piggy-bank.tsx` card above the
  form: an SVG pig whose fill rises with the ratio, "saved / target원", a
  progress bar, percent, count and remaining amount, with an inline goal form.
  The sum is computed in the browser from entries inside the goal year.
- Effects (CSS keyframes in `globals.css`, off under prefers-reduced-motion):
  the fill ripples; adding a resisted entry scrolls the card into view, drops
  one to three coins by amount, bumps the pig, floats "+amount" and rolls the
  number up; the entry that first reaches the goal throws confetti. Editing or
  deleting entries updates the numbers without effects.
- Verification: 249 backend tests passed (6 new in test_ledger.py, including
  the SQLite rebuild of a legacy table and a faked PostgreSQL path that
  asserts the exact DROP/ADD statements); frontend tsc, ESLint and the Vinext
  production build passed; the Cloudflare deploy dry run passed (1411 KiB,
  only the BACKEND_API_URL binding). Local browser smoke on the throwaway
  preview database: the existing 14 entries survived the migration, goal save,
  three resisted entries with coin, count-up and confetti animations running,
  and no horizontal scroll at 375, 768, 1024 and 1400 px.
- Not verified: the PostgreSQL migration against a real server (no local
  PostgreSQL; only the generated statements are tested). Production
  `ledger_entries` is expected to be empty until 2026-12-25, and a failed
  startup would leave the previous Render deploy serving. Take a Neon backup
  branch before deploying this, as on 2026-10-01.
- Assumptions to confirm: only resisted entries fill the piggy bank (savings
  do not); the goal is an amount in won, not a count; the year follows the
  ledger start day rather than the calendar year; one goal for every year.

## 2026-12-13 - Local draft: 2027 bucket list menu, planner menu hidden

- Request, same day as the piggy-bank draft and also local only: add a menu
  for a 2027 bucket list, and hide the planner because it is not being used.
- Backend: new `bucket_items` table (year, title up to 120 chars, nullable
  `completed_on`, timestamps) with `GET/POST /api/bucket-list` and
  `PUT/DELETE /api/bucket-list/{id}`. Input is `{title, year (default 2027,
  2000-2100), completed}`; ticking an item stores the current Asia/Seoul date,
  a later rename keeps that date and reopening clears it. New table only.
- Frontend: new 버킷리스트 view (`bucket-view.tsx`, `BUCKET_YEAR = 2027`) with
  an "achieved / total" card and progress bar, an add form, a numbered list of
  open items and a separate "이룬 것" list with the achieved date; inline
  rename, guarded delete and a small stamp animation on the date chip. The
  navigation entry sits after 가계부 (mobile label 버킷).
- Planner hidden, not removed: `PLANNER_VISIBLE = false` in `planner-app.tsx`
  drops the 플래너 navigation entry, the header "플래너에게 요청" button and the
  two Today shortcuts (`openAgent` became optional). `AgentView`, its state and
  the backend Agent and approval APIs are untouched, so setting the flag to
  true restores everything. Pending Agent actions, if any, are not reachable
  from the UI while it is hidden.
- Verification: 252 backend tests passed (3 new in test_bucket_list.py);
  frontend tsc, ESLint and the Vinext production build passed. Local browser
  smoke on the preview database: no planner entry or button anywhere, add,
  achieve and list behaviour, and no horizontal scroll at 375 and 1400 px with
  eight mobile navigation items.
- Assumptions to confirm: one list for 2027 only (the year is stored, so more
  years can be added later); no categories, notes or ordering; the bucket
  list is visible immediately rather than from a start date.

## 2026-12-13 - Piggy bank, bucket list and hidden planner: release candidate

- The owner reviewed both local drafts and asked to deploy them together.
- Release verification: 252 backend tests passed on Python 3.12; frontend tsc,
  ESLint and the Vinext production build passed; `deploy-cloudflare.mjs
  --skip-build --dry-run` passed with only the BACKEND_API_URL binding
  (1419 KiB upload, 418 KiB gzip); the secret-pattern scan of the change found
  nothing.
- Production impact: two new tables created on startup (`ledger_goal`,
  `bucket_items`) and one constraint change on the existing `ledger_entries`
  table (the entry-type CHECK is dropped and re-added with RESISTED inside one
  transaction; no row is rewritten). The bucket list menu appears right after
  the Worker deploy; the piggy bank appears with the ledger from 2026-12-25.
- Deployment order: push main, take a Neon backup branch, deploy Render
  `personal-planning-agent-api-64ij` manually, confirm `/api/bucket-list` and
  `/api/ledger/goal` in OpenAPI and the new CHECK in PostgreSQL, then the owner
  runs the Worker deploy from PowerShell.
- Deployment (2026-12-13): GitHub main `05584ac`. Neon child branch
  `backup-before-2026-12-13-release` (`br-wandering-unit-axd44r3m`, auto-delete
  after 7 days) was taken from production first. A read-only query before the
  deploy showed `ledger_entries` empty with the CHECK
  `ledger_entries_entry_type_check` (three values). Render did not start by
  itself; a manual "Deploy latest commit" on `personal-planning-agent-api-64ij`
  went Live at 18:34 KST (`/health` 200, OpenAPI lists `/api/bucket-list`,
  `/api/bucket-list/{identifier}` and `/api/ledger/goal`, unauthenticated calls
  return 401). The same query afterwards showed `ck_ledger_entries_entry_type`
  including RESISTED and unchanged counts (931 Today items, 237 meal entries,
  0 ledger entries), so the PostgreSQL migration path is now verified on the
  real database. The owner then ran the Worker deploy from PowerShell: version
  `6de7da40` is live with the APP_INTERNAL_TOKEN secret retained and `/`,
  `/api/health`, `/api/bucket-list`, `/api/ledger/goal` still 302 to Access
  without login. The ChatGPT Sites frontend still needs the owner's Codex
  publish from main. Not yet confirmed by the owner in the live app.
- The owner confirmed the 2026-12-13 release in the live app the same day.

## 2026-12-13 - Local draft: tasks due today join Today automatically

- Owner request: a saved task whose deadline (D-day) is today should appear in
  the Today checklist without pressing "오늘에 추가".
- `_materialize_today_items` now inserts a task-linked Today row for every task
  with `due_date == today` that is not COMPLETED and is not already linked for
  the day. It runs only for the current day, so past days of the week view are
  not back-filled, and overdue tasks are not added. The row is the same kind as
  a manual "오늘에 추가" (source MANUAL + task_id, shown as TASK), so completion
  stays in sync with the task in both directions.
- New table `today_task_dismissals` (task_id, item_date, unique pair, CASCADE on
  task delete). Deleting a task-linked Today row whose task is due that day
  records a dismissal so the next load does not put it back. A manual re-add
  still works. Production gets the table through `create_all`; no existing table
  changes.
- Frontend: saving a task due today refreshes the Today lists; task-linked rows
  due today show an "오늘 마감" badge instead of "할 일에서 추가".
- Verification: 256 backend tests passed (4 new in `tests/test_storage.py`);
  tsc, ESLint and the Vinext production build passed; in the local preview a
  task created with today's deadline appeared in Today at once, and after
  deleting the row it stayed away across a reload.
- The owner approved the draft and asked to deploy it. Release check: branch in
  sync with origin/main, secret-pattern scan clean, `deploy-cloudflare.mjs
  --skip-build --dry-run` passed (1420 KiB upload, 418 KiB gzip). No new Neon
  backup is taken for this one: the only schema change is a new empty table and
  `backup-before-2026-12-13-release` from earlier the same day still exists.
- Deployment (2026-12-13): GitHub main `bcaccda`. Manual "Deploy latest commit"
  on Render `personal-planning-agent-api-64ij` went live about 18:46 KST
  (`/health` 200, unauthenticated API calls 401). A read-only query on the Neon
  production branch showed `today_task_dismissals` present with three columns
  and no rows, 931 Today items as before, and one open task due that day. The
  owner ran the Worker deploy from PowerShell: version `5f9485a7` (18:47 KST) is
  live with the APP_INTERNAL_TOKEN secret retained and `/`, `/api/health`,
  `/api/today-items`, `/api/tasks` still 302 to Access without login. The
  ChatGPT Sites frontend still needs the owner's Codex publish from main. Not
  yet confirmed by the owner in the live app.
- The owner confirmed this release in the live app on 2026-12-13.

## 2026-12-14 - AI workout split fails: OpenAI retired the configured models

- Owner report: "AI로 부위 짜기" in the health tab fails.
- Evidence: Render logs show `agent_failed code=agent_upstream_failed` and 502
  for `POST /api/body/workouts/week/plan` (twice on 2026-12-14). The official
  OpenAI deprecations page lists a 2026-12-11 shutdown for `gpt-5-nano`
  (replacement `gpt-6-luna`) and `gpt-5-mini` (replacement `gpt-6.1-terra`).
  The Blueprint sets `OPENAI_MODEL=gpt-5-nano`, and the Render service has no
  `OPENAI_DIET_MODEL`, so the weekly diet review (default `gpt-5-mini`) and the
  hidden planner are broken the same way. The masked Render value itself was
  not revealed; the cause is inferred from the Blueprint, the log code and the
  shutdown date.
- Both replacements document Responses API, structured outputs and
  `reasoning.effort` low/medium, which is all these calls use. List prices per
  1M tokens: `gpt-6-luna` $0.10 in / $0.50 out, `gpt-6.1-terra` $1 in / $5 out.
- Local change: `DEFAULT_DIET_MODEL` is `gpt-6.1-terra`; `render.yaml` and the
  README example use `gpt-6-luna`; OpenAI 404/403 now map to
  `agent_model_unavailable` with a message that points at `OPENAI_MODEL`
  instead of "try again later"; other upstream failures log the exception class
  and HTTP status only. 259 backend tests passed (3 new cases).
- Not verified: no OpenAI key exists on this PC, so no real call was made with
  the new models. The first real check is the owner pressing the button after
  the deploy.
- Deployment (2026-12-14, owner approved): GitHub main `2a36ec6`. The Render
  value was confirmed as `gpt-5-nano` (only that row was revealed) and changed
  to `gpt-6-luna` with "Save, rebuild, and deploy", which built `2a36ec6` and
  went live (`/health` 200, unauthenticated calls 401). No frontend change, so
  no Worker deploy. A real call with the new model is still unverified until the
  owner presses "AI로 부위 짜기"; the Render log line for
  `POST /api/body/workouts/week/plan` shows the result.
- Verified (2026-12-14 17:07 KST): the owner pressed the button and it worked;
  the Render log shows `POST /api/body/workouts/week/plan` 200 on `gpt-6-luna`.
  The diet review on `gpt-6.1-terra` has not run yet.

## 2026-12-20 - Local draft: travel fund next to the payday assets

- Owner request: add a "여행 비용 모으기" item to the assets area.
- Interpretation (mine, not confirmed): a second amount on each payday asset
  record, tracked separately from the total and not added to it. No target
  amount was asked for, so there is no goal bar.
- `asset_snapshots.travel_amount` (BIGINT NOT NULL DEFAULT 0). New databases get
  it from `create_all`; existing ones get `ALTER TABLE asset_snapshots ADD
  COLUMN travel_amount BIGINT NOT NULL DEFAULT 0` at startup when the column is
  missing (same statement for SQLite and PostgreSQL). `AssetSnapshotInput`
  accepts `travel_amount` with default 0, so an older frontend keeps working.
- Frontend: the payday asset card has a "여행 자금" field and shows its change
  against the previous record; the asset chart gets a "자산 / 여행 자금" switch
  once any record has a travel amount (one axis for both would flatten the
  smaller line).
- Verification: 261 backend tests passed (2 new, including an old SQLite table
  gaining the column with its row kept); tsc, ESLint and the Vinext production
  build passed; in the local preview the existing preview database was migrated
  in place, a travel amount was saved and the chart switch worked; no horizontal
  overflow at 375px.
- Not verified: the ALTER on real PostgreSQL. Production `asset_snapshots` is
  expected to be empty until the ledger opens on 2026-12-25.
- The owner approved the draft and asked to deploy it. Release check: branch in
  sync with origin/main, secret-pattern scan clean, Worker deploy dry run passed.
- Deployment (2026-12-20): GitHub main `1a2f2c4`. A read-only query on the Neon
  production branch before the deploy showed `asset_snapshots` empty with five
  columns, so no backup branch was taken. Manual "Deploy latest commit" on
  Render `personal-planning-agent-api-64ij` went live about 12:45 KST
  (`/health` 200, OpenAPI lists `travel_amount`, unauthenticated calls 401).
  The same query afterwards listed `travel_amount` as the sixth column with
  1003 Today items unchanged, so the PostgreSQL ADD COLUMN path is verified on
  the real database. The owner ran the Worker deploy from PowerShell: version
  `1c44d0f2` (12:45 KST) is live with the APP_INTERNAL_TOKEN secret retained and
  `/`, `/api/health`, `/api/ledger/assets` still 302 to Access without login.
  The travel fund field sits inside the ledger page, so the owner first sees it
  when the ledger opens on 2026-12-25; it is not confirmed in the live app yet.
  The ChatGPT Sites frontend still needs the owner's Codex publish from main.

## 2026-12-24 - Local draft: supplements checklist to find what causes dizziness

- Owner request: add a supplements item that appears every day like the
  gratitude diary, with a list that can be saved and deleted and checked off.
  Purpose stated by the owner: something they take makes them dizzy and they
  want to find which one.
- Interpretation (mine, not confirmed): the request did not ask for a
  dizziness record, but checks alone cannot answer the question, so each day
  also takes one answer ("괜찮았어요" / "어지러웠어요") and the page compares,
  per supplement, dizzy days among taken and not-taken days. It is a separate
  "영양제" menu (mobile label "영양"), not a tab under 건강.
- Tables (all new, created by `create_all`; no change to existing tables):
  `supplements` (name, `archived_on`), `supplement_intakes` (supplement and
  day, unique; a row means taken), `supplement_days` (day unique, `dizzy`; a
  row means answered).
- Today prompt `영양제 기록` (`DAILY_SUPPLEMENT_PROMPT`) is added every day and
  completes when that day's dizziness answer exists, not when every supplement
  is ticked, so leaving one out on purpose still finishes the day. Clearing the
  answer reopens it. Tests switch it off in `conftest.py` like the other nudges.
- Counting rule: only answered days count; an answered day without a tick is a
  "not taken" day, including days before a supplement was listed and after it
  was removed. Deleting a supplement with intake history archives it (history
  and comparison stay, adding the same name restores it); one never taken is
  deleted. Future dates are rejected; at most 30 active supplements.
- The page states that it is a reference record, not a diagnosis, and suggests
  seeing a doctor or pharmacist if symptoms continue. No medical advice beyond
  that.
- Verification: 267 backend tests passed (6 new in `test_supplements.py`); tsc,
  ESLint and the Vinext production build passed; in the local preview the Today
  prompt opened the page, three supplements were added, checks and answers were
  saved on three different days, the prompt turned completed after the answer,
  a never-taken supplement was deleted and a taken one archived with its
  history; no horizontal overflow at 375px with nine menu items.
- The owner approved the draft and asked to deploy it. Release check: branch in
  sync with origin/main, secret-pattern scan clean, Worker deploy dry run passed.
- Deployment (2026-12-25): GitHub main `3660b7c`. Only new tables are added, so
  no Neon backup branch was taken. The Render dashboard was logged out; the
  owner logged in and manual "Deploy latest commit" on
  `personal-planning-agent-api-64ij` went live about 07:54 KST (`/health` 200,
  OpenAPI lists the four `/api/supplements` paths, unauthenticated calls 401).
  A read-only query on the Neon production branch then showed `supplements`,
  `supplement_intakes` and `supplement_days` with the expected columns and no
  rows, and 1058 Today items, so the tables are verified on real PostgreSQL.
  The owner ran the Worker deploy from PowerShell: version `aa47c3ea` (07:55
  KST) is live with the APP_INTERNAL_TOKEN secret retained and `/`,
  `/api/health`, `/api/supplements` still 302 to Access without login.
  Not confirmed by the owner in the live app yet. The ChatGPT Sites frontend
  still needs the owner's Codex publish from main.

## 2026-12-25 - Local draft: expense categories and a monthly savings plan

- Owner request (with a screenshot of another app's "월급 계획" tab as the
  model): let expenses be given a category (식대, 교통비, 취미, 기타, and one
  for relationships whose name they were unsure of), get monthly statistics such
  as how much of 식대 was "안 써도 됐음" versus "꼭 필요", and add a savings
  plan that they can define and tick off as completed.
- Already there: every expense has a necessity level (ESSENTIAL / FLEXIBLE /
  AVOIDABLE), so only the category was missing for the statistics.
- Interpretation (mine, not confirmed):
  - Categories are a fixed list: FOOD 식대, TRANSPORT 교통비, HOBBY 취미,
    SOCIAL "모임·경조사" (my name for the relationships category), ETC 기타.
  - "달마다" follows the ledger's pay cycle (25th to 24th), like every other
    ledger summary, not the calendar month.
  - The savings plan has names and amounts only; the screenshot's salary total,
    unallocated amount and item type tags were left out because the owner said
    it is precisely a savings plan. A cycle is started explicitly, as in the
    screenshot, and keeps its own copy of the plan.
  - Ticking a plan item does not create a ledger SAVING entry.
- `ledger_entries.category` (VARCHAR(16), nullable, no CHECK so the list can
  grow without a constraint migration; the input model validates it). Existing
  databases get `ALTER TABLE ledger_entries ADD COLUMN category VARCHAR(16)` at
  startup, before the older type-CHECK rebuild that copies every column. The
  backend accepts an expense without a category (older rows, older client);
  the form requires one for every new or edited expense.
- New tables `saving_plan_items` (the standing plan, rewritten as a whole on
  save) and `saving_plan_checks` (one row per item and pay cycle with name,
  amount, completed, completed_on). A cycle must start on the 25th, may not be
  in the future, and can be deleted and started again.
- Frontend: category chips in the expense form, a per-category breakdown by
  necessity in the cycle summary, a third chart (stacked by necessity over six
  cycles with a category picker), and a "저축 계획" tab inside the ledger page.
  Necessity and category labels now live in `ledger-utils.ts`.
- Verification: 274 backend tests passed (7 new in `test_saving_plan.py`; the
  legacy-table test in `test_ledger.py` now rebuilds the old table with an
  explicit column list, which also covers a table missing both RESISTED and
  category); tsc, ESLint and the Vinext production build passed. In the local
  preview the existing database gained the column with its 17 entries kept;
  a categorized expense was saved through the form (the save button stays
  disabled until both category and necessity are chosen); the breakdown and the
  category chart showed the seeded data; a plan was created, a cycle started and
  an item ticked; no horizontal overflow at 375px.
- Not verified: the ALTER and the new tables on real PostgreSQL. Not committed
  or deployed; waiting for the owner's go-ahead.

## 2026-12-25 - Local draft: GPT review of a pay cycle's spending

- Owner request: add a GPT evaluation to the ledger, like the weekly diet
  review. While it was being built the owner asked to move it: small, under the
  "작성 완료" box, and shown large only when they click it.
- `app/ledger_review.py` follows `app/diet.py`: bounded `LedgerAnalysis`
  (summary, biggest_issue, good_points, cut_candidates, next_actions), strict
  JSON schema, `reasoning.effort` low, `store=False`. The service builds the
  payload with every total already calculated (totals, by necessity, by category
  with the necessity split, the previous cycle's totals, the cycle's expenses
  capped at the 300 largest, resisted purchases, the cycle's savings checklist).
  The instructions tell the model to trust the owner's own necessity labels, to
  treat a cycle in progress as a partial record, and not to recommend financial
  products.
- Interpretation (mine, not confirmed): one review per pay cycle (the cycle
  shown in the summary), not per week, because the ledger's statistics are per
  cycle. `ledger_reviews` keeps one row per cycle with the expense total and
  count it was based on; the page says when records changed afterwards.
- Model: `OPENAI_LEDGER_MODEL` if set, otherwise `OPENAI_MODEL` (gpt-6-luna in
  production, the model the workout planner is verified to work with), not the
  diet review's default.
- UI: a one-line "AI 가계부 평가" card under the "작성 완료" box; its button
  opens a dialog with the "GPT로 평가하기" button and the saved review.
- Privacy note shown in the dialog: the cycle's places and amounts are sent to
  OpenAI when a review is requested. Nothing is sent without that click.
- Verification: 282 backend tests passed (8 new in `test_ledger_review.py`,
  including the payload numbers, the cap, replacement of a cycle's review, an
  injected runner through the API and 503 without a key); tsc, ESLint and the
  Vinext production build passed. In the local preview the card sits under the
  "작성 완료" box and the dialog renders a hand-written sample review (inserted
  into the throwaway preview database, marked "(예시)"); it scrolls inside the
  screen at 375px.
- Not verified: a real OpenAI call. This PC has no API key, so the request
  format and the quality of the text can only be checked in production.
  Not committed or deployed; waiting for the owner's go-ahead.

### Deployment record (2026-12-25, categories + savings plan + GPT ledger review)

- Owner said "배포하자". Release check: main in sync with origin, secret scan
  of the diff clean, Worker dry run passed.
- GitHub main: `cf4acfc` (one commit for categories, the savings plan and the
  GPT ledger review).
- Neon before the deploy (read-only): 5 ledger rows, no `category` column, none
  of the new tables.
- Render: manual "Deploy latest commit" of `cf4acfc`, live about 14:17 KST.
  `/health` 200; OpenAPI lists `/api/ledger/reviews`, `/api/ledger/reviews/analyze`
  and the four `/api/ledger/saving-plan` paths; 401 without the token.
- Neon after the deploy (read-only): still 5 ledger rows, `category` column
  added (0 rows with a value), `ledger_reviews`, `saving_plan_checks` and
  `saving_plan_items` exist with 0 rows. So the startup ALTER and the new
  tables work on PostgreSQL.
- Cloudflare Worker: the owner ran the deploy; version
  `48b0d01d-6ee4-4b55-ae2f-33bab9b33c28`, `APP_INTERNAL_TOKEN` still set, `/`,
  `/api/health`, `/api/ledger/reviews` and `/api/ledger/saving-plan` answer 302
  to Cloudflare Access.
- Still not verified: a real GPT ledger review in production (first click of
  "GPT로 평가하기" in the live app), and the owner's own check of the new screens.

## 2026-12-25 - Local draft: savings plan ticks write to the ledger

- Owner request: ticking an item in the savings plan should be linked to the
  ledger automatically.
- Ticking a check inserts a SAVING ledger row (the item's name and amount) and
  stores its id in the new `saving_plan_checks.ledger_entry_id`. Unticking, or
  deleting the cycle's record, deletes that row. Deleting the row in the ledger
  keeps the tick and clears the link. Startup adds the column to an existing
  table with `ALTER TABLE saving_plan_checks ADD COLUMN ledger_entry_id INTEGER`.
- Interpretation (mine, not confirmed): the row is dated the day of the tick,
  except a late tick for an earlier cycle, which is dated that cycle's last day
  so the money counts in its own cycle. Items ticked before this change have no
  ledger row and are not back-filled (the owner may have entered them by hand).
- UI: the checklist says ticks are written to the ledger and shows
  "가계부에 기록됨"; the ledger list marks such rows "저축 계획에서 체크"; the
  ledger entries are reloaded after a tick, an untick or a cycle delete.
- Verification: 285 backend tests passed (3 new: write and remove, late tick
  date and cycle delete, the column added to an older table); tsc, ESLint and
  the Vinext production build passed. In the local preview a tick created the
  savings row with the badge and the day's savings total, and unticking removed
  it.
- Not verified: the ALTER on production PostgreSQL (after deploy).
  Not committed or deployed; waiting for the owner's go-ahead.

### Deployment record (2026-12-25, savings plan ticks write to the ledger)

- Owner said "배포하자". Release check: main in sync with origin, secret scan
  of the diff clean, Worker dry run passed.
- GitHub main: `55a4924`.
- Render: manual "Deploy latest commit" of `55a4924`, live about 14:41 KST.
  `/health` 200; OpenAPI shows `ledger_entry_id` on the savings check; 401
  without the token.
- Neon after the deploy (read-only): `saving_plan_checks.ledger_entry_id`
  exists as integer; 5 ledger rows, 4 plan items, 4 checks, none ticked and none
  linked, so no earlier tick is missing a ledger row.
- Cloudflare Worker: the owner ran the deploy; version
  `167179eb-02c2-4f09-b50b-3c380cc8c638`, `APP_INTERNAL_TOKEN` still set, `/`,
  `/api/health` and `/api/ledger/saving-plan` answer 302 to Cloudflare Access.
- Still not verified: the owner's own tick in the live app, and a real GPT
  ledger review in production.

## 2026-12-25 - Local draft: supplements "기록 완료", next-day dizziness, asset prompt guidance

- Owner report: (1) wants to keep a supplement list and tick what was taken each
  day; (2) opened "자산 기록" from the Today checklist, pressed complete, and the
  checklist item did not complete, and the same happened with supplements;
  (3) dizziness can only be judged the next day, not the same day.
- Diagnosis (read-only query on production): no asset total had been saved at
  all, and "작성 완료" settles only "가계부 쓰기"; the supplement item needed a
  dizziness answer, which the owner cannot give the same day. Neither was a
  save that failed to sync.
- Supplements: today's "영양제 기록" is now settled only by a "기록 완료" button
  on the supplements page (`PUT /api/supplements/today/status`), like the ledger
  and diet prompts; ticking alone or answering does not complete it. The
  dizziness answer is refused for today ("다음 날부터") and, without a date,
  means yesterday. The page asks about yesterday in a banner on top, shows
  yesterday's ticks next to the question, and keeps the question on past days.
  The Today checkbox for the item opens the supplements page.
- Asset prompt: the "자산 기록" item opens the ledger focused on the payday
  asset field; the field is highlighted with "저장하면 완료됩니다", and the
  "작성 완료" box says that button does not settle "자산 기록" and offers
  "자산 적으러 가기".
- Interpretation (mine, not confirmed): an explicit button rather than
  completing on the first tick, because supplements taken later in the day
  would otherwise be ticked after the item already looked done.
- Verification: 286 backend tests passed (supplement tests rewritten, one
  added); tsc, ESLint and the Vinext production build passed. In the local
  preview: the asset item opened the ledger with the field focused, saving a
  total completed it; "기록 완료" completed the supplement item; the yesterday
  banner appeared when yesterday was unanswered and went away after answering;
  no horizontal overflow at 375px.
- No schema change. Not committed or deployed; waiting for the owner's go-ahead.

### Deployment record (2026-12-25, supplements "기록 완료" and asset prompt guidance)

- Owner said "배포하자". Release check: main in sync with origin, secret scan
  of the diff clean, Worker dry run passed.
- GitHub main: `273cbe3`.
- Render: manual "Deploy latest commit" of `273cbe3`, live about 15:20 KST.
  `/health` 200; OpenAPI lists `/api/supplements/today/status`; 401 without the
  token. No schema change, so no database check was needed.
- Cloudflare Worker: the owner ran the deploy; version
  `e2cc1606-bb61-4f63-9aeb-cc0a3eabacd7`, `APP_INTERNAL_TOKEN` still set, `/`,
  `/api/health` and `/api/supplements` answer 302 to Cloudflare Access.
- Still not verified: the owner's own check in the live app, and a real GPT
  ledger review in production.

## 2026-12-26 - Local draft: likes and dislikes ("취향" menu)

Owner request (with a screenshot of a short video): write down what they like
and what they dislike in two separate lists, to see their own taste. An earlier
proposal the same day to regroup the menus was cancelled by the owner ("맘에
안들어 그냥 취소할게"), so this is one more top-level menu, not a regrouping.

- Table `taste_items` (`kind` LIKE/DISLIKE, `content` up to 200 chars). Created
  by `metadata.create_all`; no hand-written migration.
- API: `GET/POST /api/tastes`, `PUT/DELETE /api/tastes/{id}`. PUT may change the
  side. The same text (case-insensitive) twice on one side is 409; the same
  text on both sides is allowed. 300 items per side.
- Frontend: `components/planner/taste-view.tsx`, menu entry "취향" between
  버킷리스트 and 영양제. Two cards side by side on wide screens, stacked on
  narrow ones. No LLM call.
- Checks: 290 backend tests pass (`tests/test_tastes.py` adds 4); tsc, ESLint
  and the vinext build exit 0. Preview: add, duplicate refused with the typed
  text kept, move to the other side, edit, delete; no overflow at 375px.
- The mobile bottom bar now holds 10 items (about 37px each at 375px).
- Not committed, not deployed.

## 2026-12-27 - Local draft: the meal form remembers the last meal type

Owner request: "구분을 마지막 사용한 데이터를 저장하고 있도록 수정". The meal
form reset 구분 to 아침 after every save.

- `frontend/components/planner/weight-view.tsx`: the meal type picked or saved
  last is kept in `localStorage` (`planner.lastMealType`) and used when the form
  resets and on later visits. It is per browser, not synced between devices;
  with storage blocked the form starts on 아침 as before. No backend change.
- Checks: tsc, ESLint and the vinext build exit 0. Preview: saved a 저녁 meal,
  the form stayed on 저녁 after the save and after a reload.
- Not committed, not deployed (same working tree as the 취향 menu above).

## 2026-12-28 - Local draft: "전월 카드값" entry type, necessity drill-down

Owner: last month's credit card payment made "남은 돈" disagree with the bank
account. After advice, the owner asked for an entry that lowers the money left
without counting as spending, and (corrected mid-task from the category
section) for the necessity levels to open the expenses behind them.

- New ledger `entry_type` `CARD_BILL` ("전월 카드값"): a card payment for
  purchases never entered as expenses. No necessity or category.
  `balance = income - expense - saving - card_bill`. It is skipped by
  `_cycle_stats`, so it is not in the review payload, and by the charts.
- Migration: `_migrate_ledger_entry_types` now replaces any type CHECK that
  lacks `CARD_BILL` (SQLite table rebuild, PostgreSQL drop and add by name).
  Production has the 2026-12-13 check, so the next start replaces it once.
- Frontend: fifth choice "카드값" in the entry form with an explanation, a
  "전월 카드값 n건" row under the four tiles, and the formula line names it.
  Each row of "지출은 얼마나 꼭 필요했나요" is a button that lists its
  expenses (largest first) with date and category.
- Checks: 292 backend tests pass; tsc, ESLint and the vinext build exit 0.
  Preview: the older SQLite check was widened on restart; a 100,000 card bill
  lowered the balance by 100,000 while the expense total and the level shares
  stayed the same; opening "안 써도 됐음" listed its two expenses.
- Not committed, not deployed. Still pending from 2026-12-27: the owner has not
  run the Worker deploy for `55989a8` (취향 menu, last meal type).

### Deployment record (2026-12-28, 취향 menu, last meal type, card bill type, necessity drill-down)

- Owner said "배포하자" twice: on 2026-12-27 for the 취향 menu and the last
  meal type (`55989a8`), and on 2026-12-28 for the card bill type and the
  necessity drill-down (`e16c35a`). The Worker deploy for the first one was not
  run, so one Worker deploy on 2026-12-28 carried all four changes.
- Release checks both times: main in sync with origin, secret scan of the diff
  clean, backend tests pass (290, then 292), build and Worker dry run passed.
- Render: manual "Deploy latest commit" of `55989a8` (2026-12-27; OpenAPI lists
  `/api/tastes`, 401 without the token) and of `e16c35a` (2026-12-28; OpenAPI
  carries `CARD_BILL`, `/health` 200, `/api/ledger` 401 without the token).
- Neon (read-only): `taste_items` exists with 0 rows after the first deploy;
  after the second, `ck_ledger_entries_entry_type` lists `CARD_BILL` and
  `ledger_entries` still holds its 19 rows.
- Cloudflare Worker: the owner ran the deploy; version
  `83a45bd2-2c7a-497a-b29c-99b7703ea467` (2026-12-28 04:18 UTC),
  `APP_INTERNAL_TOKEN` still set, `/`, `/api/health`, `/api/tastes` and
  `/api/ledger` answer 302 to Cloudflare Access.
- Still not verified: the owner's own check in the live app.
