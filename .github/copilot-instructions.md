# Copilot instructions for EuroBot

> See [`AGENTS.md`](../AGENTS.md) at the repo root for the full working
> agreement, including the **git policy: never stage, commit, or push**.

## Git policy

**Never run `git add`, `git commit`, or `git push`.** Staging and committing are
the user's responsibility, always — including when checks pass and the task
looks done. Leave changes in the working tree and report what you changed.
Read-only git commands (`git status`, `git diff`, `git log`) are fine.

## Monorepo layout

EuroBot is a single repository. There are **no sibling repositories** to
discover.

| Path | Project |
| --- | --- |
| `api/` | FastAPI backend (Python 3.12), MongoDB, ChromaDB |
| `web/` | Main frontend (Next.js 16) + embeddable chat widget |
| `landing-page/` | Marketing site (Next.js 16) + Supabase waitlist |

For implementation tasks with acceptance criteria, prefer the custom agent
profile `.github/agents/full-stack-delivery.agent.md`.

Unless the user explicitly scopes the task ("frontend only", "backend only"),
inspect the relevant projects and decide whether the change is backend,
frontend, or coordinated across both.

Preferred sequence for full-stack work:

1. **Compliance gate.** Assess every feature or change for EU GDPR and EU AI Act
   compatibility **before** editing files. If the requested approach would
   create a compliance conflict, **stop before editing** and surface the
   specific issue together with a compliant alternative. Do not silently pick
   the compliant variant, and do not silently implement the non-compliant one.
   If a compliance question is genuinely open, ask it rather than assuming.
   Never present a technical change as legal certification. Reference:
   `docs/compliance/eu-compliance-plan.md`.
2. Backend lead defines and implements the backend/API contract first.
3. Frontend lead consumes the backend handoff and updates clients, types, hooks, and UI.
4. Reviewer checks every touched project against the original task and acceptance criteria, including the compliance assessment from step 1.
5. Run automated checks for each touched project.
6. Run the app locally when manual validation is needed and ask the user to confirm.
7. Hand the change to the user to commit. Do not commit or push it yourself.

## Build, test, and lint commands

Backend commands run from `api/`. The stack is Docker-based, so the container
variants need `make up` first and require no local Python 3.12.

- Start the stack: `cd api && docker compose up` (or `make up` from the root)
- Run tests (matches CI): `pytest --tb=short -v` — or `make test-api`
- Run one test: `pytest tests/auth/test_service.py::test_login_success -v`  
  (or use `pytest tests/auth/test_service.py -k login -v`)
- Lint: `ruff check app tests` — or `make lint-api`
- Format check: `ruff format app tests --check` — or `make format-check-api`
- Auto-fix lint: `ruff check app tests --fix`
- Auto-format: `ruff format app tests`

Frontend commands run from `web/` or `landing-page/`:

- `npm run dev` (web on :3000, landing-page on :3001)
- `npm run lint`, `npm run format:check`, `npm run build`
- `npm run build:widget` (web only) — rebuilds the committed `public/widget.js`

**Neither frontend has any tests.** No test runner is installed in either. Do
not report a frontend change as verified on the strength of lint alone.

`make help` from the repo root lists every target.

## High-level architecture

> Paths in this section and the next are relative to `api/` — e.g. `app/main.py`
> is `api/app/main.py` from the repo root.

- FastAPI app bootstraps in `app/main.py`: config-driven logging, `DynamicCORSMiddleware`, and a single aggregated API router from `app/api/routes.py`.
- API is organized by feature slice under `app/api/<domain>/` (auth, user, enterprise, conversation, documents, enterprise_settings, etc.), typically split into `router.py` (HTTP contract), `service.py` (business logic), `repository.py` (Mongo persistence), and `models.py` (Pydantic schemas/enums).
- Persistence is async MongoDB (`motor`) via `app/api/infrastructure/database.py`. `BaseRepository` centralizes CRUD and normalizes Mongo `_id` to string `id`.
- Conversation flow combines:
  - REST + SSE for message streaming (`/conversations/{id}/messages` returns `StreamingResponse`)
  - WebSockets for live updates (`/conversations/{id}/ws`) and org-level event feeds (`/conversations/events/organization/ws`)
  - status transitions and broadcasts coordinated in `conversation_service.py` through websocket managers.
- Document ingestion (`app/api/documents/service.py`) is multi-step: validate file → extract text (PDF/DOCX/TXT) → chunk text → persist document/chunks in Mongo → index chunks in Chroma vector store (`app/api/infrastructure/langchain/vector_store.py`) → update org usage/cost; failures trigger rollback/deletion.
- Retrieval/assistant behavior is in LangChain integration (`app/api/infrastructure/langchain/`), especially `rag_chain.py` and `config.py`, with context filtering by enterprise/org id.

## Key repository conventions

- Use FastAPI dependency injection throughout constructors with `Annotated[..., Depends(...)]` (services depend on repositories/services; repositories depend on `get_database`).
- Keep role/permission checks explicit at router boundaries using auth dependencies (`require_employee`, `require_user_or_anonymous`, etc.) from `app/api/auth/dependencies.py`.
- Treat GDPR and EU AI Act obligations as explicit, checkable requirements, not background context. The controls live in `app/api/pii/` (masking), `consent/`, `audit/` (hash-chained; `AuditRecord` is `extra="forbid"`, so personal data cannot be attached), `security/`, `ai_marking/` (Art. 50 disclosure), retention TTLs in `app/api/infrastructure/indexes.py`, and the data-rights routes under `app/api/user/`. A new collection holding personal data needs a TTL entry; the audit and incident collections deliberately have none.
- Keep admin auth isolated from customer auth: admin JWT handling lives in `app/api/admin/auth_service.py` and uses separate `ADMIN_JWT_SECRET_KEY`.
- Central runtime config is `app/config.py`; env values are loaded once and accessed via `config[...]`/`config.get(...)`. Non-test startup enforces JWT secret length and secret separation.
- Repository outputs and API response mapping are explicit: repositories return dicts with string `id`, and services map those dicts into response models (often via `_to_response` helpers).
- Tests are async-first (`pytest-asyncio`, `httpx.AsyncClient` + `ASGITransport`) with shared fixtures in `tests/conftest.py`; external integrations (e.g., vector store/signup-code checks) are overridden/mocked there.
- Test data builders live in `tests/**/steps.py`; follow that pattern when adding complex test payloads/fixtures.
