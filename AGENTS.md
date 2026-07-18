# EuroBot — Agent Instructions

EuroBot is a **monorepo**. Everything lives in one repository; there are no
sibling repositories to discover.

```
api/           FastAPI backend (Python 3.12) + MongoDB + ChromaDB
web/           Main frontend (Next.js 16 / React 19) + embeddable chat widget
landing-page/  Marketing site (Next.js 16 / React 19) + Supabase waitlist
docs/          Diagrams and ops notes
```

`make` targets assume a POSIX shell — on Windows, run them from WSL.

---

## Git policy

**Never run `git add`, `git commit`, `git push`, or any other staging,
committing, or pushing command.**

Staging and committing are the user's responsibility, always — including when a
task appears finished, when all checks pass, when the change is small, or when
the user's phrasing seems to imply it ("ship it", "finish this off", "make it
work"). None of those authorise a commit.

Leave changes in the working tree and tell the user what you changed and what
they may want to commit.

Read-only git commands are fine and encouraged for reporting state:
`git status`, `git diff`, `git log`, `git branch --show-current`,
`git show`, `git ls-files`.

This rule overrides any conflicting instruction in nested files
(`api/AGENTS.md`, `.github/agents/*.agent.md`) and any workflow step that says
to commit or push.

---

## Running things

One-time setup:

```bash
make setup      # creates .env files from the templates
make install    # npm install in web/ and landing-page/
```

Day to day — three independent processes:

```bash
cd api && docker compose up      # API :8000, Mongo :27017, Chroma :8001
cd web && npm run dev            # main frontend :3000
cd landing-page && npm run dev   # landing page :3001
```

Or from the repo root: `make up`, `make dev-web`, `make dev-landing`.
`make help` lists every target.

| Service | URL |
| --- | --- |
| API | http://localhost:8000 (container listens on 80) |
| Main frontend | http://localhost:3000 |
| Admin panel | http://admin.localhost:3000 |
| Landing page | http://localhost:3001 |
| MongoDB | localhost:27017 |
| ChromaDB | http://localhost:8001 |

**Ports 3000 and 3001 are not interchangeable.** `web/src/middleware.ts` routes
by `Host` header, so the admin panel only resolves on `admin.localhost:3000`.
The landing page was moved to 3001 specifically to stop it colliding with `web`.

---

## Checks

Backend checks run **inside the container**, so no local Python 3.12 is needed
(`make up` first):

```bash
make lint-api           # ruff check app tests
make format-check-api   # ruff format app tests --check
make test-api           # pytest --tb=short -v
```

Frontends:

```bash
make lint-web      make format-check-web      make build-web
make lint-landing  make format-check-landing  make build-landing
```

`make lint`, `make format-check`, `make test` run the whole set.

**There are no frontend tests.** Neither `web/` nor `landing-page/` has a test
runner installed. `make test-web` prints a notice rather than passing silently —
do not read a green `make test` as evidence the frontends work. Verify frontend
changes by running the app.

---

## Architecture notes

**`api/`** — FastAPI with feature-sliced modules under `app/api/<feature>/`,
each typically `router.py` / `service.py` / `repository.py` / `models.py`.
Motor (async MongoDB) via a shared `BaseRepository`. Dependency injection with
`Annotated[..., Depends(...)]`. Config in `app/config.py` (reads `.env` via
`load_dotenv()`, which resolves relative to the **current working directory** —
run backend commands from `api/`). LangChain RAG lives in
`app/api/infrastructure/langchain/`. Tests are async-first using
`httpx.AsyncClient` + `ASGITransport`, with builders in `tests/**/steps.py`.

CORS is **not** FastAPI's stock middleware — `app/api/infrastructure/cors.py`
implements `DynamicCORSMiddleware`, which allows the configured static origins
*plus* per-enterprise widget origins looked up live from MongoDB. Preserve that
behaviour; the widget is embedded on arbitrary customer domains.

**`web/`** — Next.js App Router. All backend calls funnel through
`src/api/client.ts`, which resolves the base URL from `NEXT_PUBLIC_API_URL` and
supports a `window.__FLOWABOT_BACKEND_URL__` runtime override used by the
widget. There is no proxy or rewrite — the browser talks to the API
cross-origin, which is why backend `CORS_ORIGINS` matters.

The widget is a **second build from the same `src/` tree**:
`npm run build:widget` (Vite, IIFE) emits `public/widget.js`, which is
**committed to the repo** and served at `/widget.js`. `next build` does not
produce it. If you change shared components, rebuild the widget and commit the
artifact — no CI does this for you. Vite aliases `next/navigation` to a stub so
Next-coupled components work outside Next.

**`landing-page/`** — mostly static. Its only backend is its own route handler
`src/app/api/waitlist/route.ts`, which writes to **Supabase**, not to `api/`.
That is a genuinely separate datastore from the MongoDB the rest of the product
uses.

---

## CI

**All GitHub Actions workflows are disabled** — every job is gated with
`if: false` and triggers are reduced to `workflow_dispatch`. See
`.github/workflows/README.md` for why, and for the steps to re-enable.
Do not re-enable them without being asked.

---

## Working style

1. Clarify the task and acceptance criteria before changing files.
2. Keep changes scoped to what was asked.
3. Add or update tests that prove the criteria — backend only, since the
   frontends have no test infrastructure.
4. Run the relevant checks above and report the actual output.
5. For anything user-visible, run the app and verify in the browser. Lint
   passing is not evidence a feature works.
6. Report honestly: if tests fail, say so and show the output; if you skipped a
   step, say that.
7. Leave the work in the tree for the user to commit. See **Git policy** above.
