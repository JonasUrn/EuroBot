# api/ — Backend Agent Instructions

> **The root [`AGENTS.md`](../AGENTS.md) is the source of truth.** Read it
> first. This file covers only what is specific to the `api/` project.
>
> This is a **monorepo**. An earlier version of this file described a
> two-repository layout with the frontend at `../CS-bot-frontend` — that is
> obsolete. The frontend is at `../web` and the landing page at
> `../landing-page`, in this same repository and this same git history. There
> are no sibling repositories to discover and no matching branches to keep in
> sync across repos.

## Git policy

**Do not run `git add`, `git commit`, `git push`, or another mutating Git
command unless the user explicitly requests it in the prompt or invokes a
submission skill whose workflow includes it.** Passing checks or completing the
task is not authorization. When authorized, keep the operation scoped to the
requested changes and obey any additional approval gate in the invoked skill.

Without explicit authorization, leave changes in the working tree and tell the
user what they may want to commit.

Read-only git commands (`git status`, `git diff`, `git log`) are fine.

The root `AGENTS.md` Git policy is authoritative if another instruction differs.

## Running the backend

```bash
cd api && docker compose up        # api :8000, mongo :27017, chroma :8001
```

The container listens on port 80 and Compose publishes it as host 8000 — that is
intentional, the production Azure image expects 80. The Compose project is named
`eurobot`.

`docker-compose.yml` adds a `--reload` command override on top of the bind mount
of `api/` into `/code`, so source edits take effect without a rebuild.

## Checks

From `api/`, with the stack running:

```bash
docker compose exec api pytest --tb=short -v
docker compose exec api ruff check app tests
docker compose exec api ruff format app tests --check
```

Or from the repo root: `make test-api`, `make lint-api`, `make format-check-api`.
Running them in the container means no local Python 3.12 venv is required.

Tests need MongoDB, which Compose provides. `pytest.ini` pins
`DATABASE_NAME=cs_support_bot_test`, so the dev database is untouched, and
`ENVIRONMENT=test` relaxes the JWT secret-strength checks in `app/config.py` so
tests run without real secrets.

## Default workflow

1. Clarify the task, acceptance criteria, and constraints.
2. Produce a short implementation plan before changing files.
3. Implement only what was asked.
4. Add or update tests that prove the acceptance criteria.
5. Run the checks above and report the actual output.
6. Run the app when manual validation is needed (`docker compose up`, plus
   `npm run dev` in `web/` or `landing-page/` if the change is user-visible).
7. Ask the user to manually test the affected flow and wait for confirmation.
8. Re-run lint/format if manual testing produced fixes.
9. Hand the change over for the user to commit. See **Git policy** above.

## Things that will bite you

- **`app/config.py` calls bare `load_dotenv()`**, which resolves `.env` by
  walking up from the *current working directory*. Run backend commands from
  `api/` — from the repo root it will not find `api/.env`.
- **CORS is custom.** `app/api/infrastructure/cors.py` implements
  `DynamicCORSMiddleware`: configured static origins *plus* per-enterprise
  widget origins read live from the Mongo `enterprise_settings` collection
  (60s cache). Do not swap in FastAPI's stock `CORSMiddleware` — the widget is
  embedded on arbitrary customer domains and depends on this.
- **`CORS_ORIGINS` must list every local frontend origin**:
  `http://localhost:3000` (web), `http://admin.localhost:3000` (admin panel),
  `http://localhost:3001` (landing page).
- **`tests/conftest.py` rewrites `localhost` to `mongo`** when it detects
  `/.dockerenv`, matching the Compose service name. Renaming that service breaks
  in-container test runs.

## Structure

Feature slices under `app/api/<domain>/`, typically `router.py` (HTTP contract),
`service.py` (business logic), `repository.py` (Mongo persistence), and
`models.py` (Pydantic schemas). Async MongoDB via Motor behind a shared
`BaseRepository` that normalises `_id` to a string `id`. Dependency injection
throughout with `Annotated[..., Depends(...)]`. Admin auth is deliberately
isolated in `app/api/admin/auth_service.py` with its own `ADMIN_JWT_SECRET_KEY`.

Tests are async-first (`httpx.AsyncClient` + `ASGITransport`), shared fixtures in
`tests/conftest.py`, data builders in `tests/**/steps.py`.

For role definitions and the delivery playbook, see
[`.agents/task-delivery-agent.md`](.agents/task-delivery-agent.md).
