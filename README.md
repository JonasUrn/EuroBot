# EuroBot

Monorepo for the Flowabot customer-support product: a RAG-backed support bot
with an embeddable chat widget, an admin panel, and a marketing site.

```
EuroBot/
├── api/            FastAPI backend (Python 3.12) + MongoDB + ChromaDB
├── web/            Main frontend (Next.js 16 / React 19) + chat widget
├── landing-page/   Marketing site (Next.js 16 / React 19) + Supabase waitlist
├── docs/diagrams/  Schema diagram generators
└── Makefile        Task runner - `make help` (run from WSL on Windows)
```

Consolidated from three repositories (`CS-bot-backend`, `CS-bot-frontend`,
`CS-bot-landing-page`), which remain on GitHub as the historical archive.

---

## Prerequisites

| Tool | Version | Notes |
| --- | --- | --- |
| Docker | 20.10+ | Runs the whole backend stack; no local Python needed |
| Node.js | 20+ (22 recommended) | See `.nvmrc` |
| GNU Make | any | Optional — every target maps to a plain command |

**On Windows, run `make` from WSL.** The Makefile assumes a POSIX shell; under
cmd.exe or PowerShell GNU make would pick `cmd.exe` and the recipes would not
parse. Everything else (`docker compose`, `npm run dev`) works fine from any
shell — `make` is a convenience layer, not a requirement.

No local Python is needed. The backend runs in Docker, and the `make` targets
for lint/format/test execute inside the container.

---

## Quickstart

```bash
make setup     # create .env files from templates
make install   # npm install in web/ and landing-page/
```

Then fill in `api/.env` (API keys, JWT secrets) and
`landing-page/.env.local` (Supabase). `web/.env.local` works as-is for local
development.

Now start the three pieces — **separate terminals**, they are independent:

```bash
cd api && docker compose up      # backend
cd web && npm run dev            # main frontend
cd landing-page && npm run dev   # landing page
```

Equivalently, from the repo root: `make up`, `make dev-web`, `make dev-landing`.

### Ports

| Service | URL |
| --- | --- |
| API | http://localhost:8000 |
| Main frontend | http://localhost:3000 |
| Admin panel | http://admin.localhost:3000 |
| Landing page | http://localhost:3001 |
| MongoDB | localhost:27017 |
| ChromaDB | http://localhost:8001 |

Two things about ports that are easy to trip over:

- **The API container listens on 80**, published to host 8000. That is
  deliberate — the production Azure image expects port 80. `web` defaults to
  `http://localhost:8000`, so the mapping matches out of the box.
- **The landing page runs on 3001, not 3000.** Both Next apps used to default to
  3000. `web` keeps 3000 because `web/src/middleware.ts` routes by `Host` header
  and the admin panel only resolves at `admin.localhost:3000`. Moving `web`
  would break admin routing, so the landing page moved instead.

`admin.localhost` resolves to 127.0.0.1 in most modern browsers with no
hosts-file entry needed.

---

## Make targets

`make help` prints the full list. The ones you will actually use:

| Target | What it does |
| --- | --- |
| `make setup` | Create `.env` files from templates (idempotent) |
| `make install` | `npm install` in both frontends |
| `make up` / `make down` | Start / stop the backend stack |
| `make dev-web` / `make dev-landing` | Frontend dev servers |
| `make lint` / `make lint-fix` | Ruff + ESLint across everything |
| `make format` / `make format-check` | Ruff format + Prettier |
| `make test` | pytest (see the caveat below) |
| `make build-widget` | Rebuild `web/public/widget.js` |
| `make clean` / `make clean-all` | Drop caches / also node_modules + volumes |

Backend lint, format, and test targets run **inside the api container**, so you
need `make up` first — but you never need a local Python 3.12 venv.

Every target is a thin wrapper around a plain command. Run `make` from WSL on
Windows; if you would rather not use make at all, `make help` shows exactly what
each target runs so you can invoke it directly.

---

## Testing

Backend tests are real: pytest with a live MongoDB from the Compose stack,
writing to `cs_support_bot_test` (`pytest.ini` sets this, so your dev database
is untouched).

```bash
make up && make test-api
```

**The frontends have no tests at all.** No jest, vitest, playwright, or
testing-library in either project. `make test-web` prints a notice rather than
exiting 0 silently, so a green `make test` is never mistaken for frontend
coverage. Verify frontend changes by running the app.

---

## The chat widget

`web/` produces two builds from one `src/` tree: the Next app, and a standalone
IIFE bundle that customers embed on their own sites.

```bash
make build-widget    # -> web/public/widget.js, served at /widget.js
```

`web/public/widget.js` is **committed to the repository**. `next build` does not
regenerate it and no CI job builds it, so if you change shared components you
must rebuild and commit the artifact yourself.

Manual test harness: http://localhost:3000/test-widget.html (a mock customer
page — checks Shadow-DOM style isolation, streaming, and auth).

---

## CI/CD

**All GitHub Actions workflows are currently disabled.** Every job is gated with
`if: false` and triggers are reduced to `workflow_dispatch`.

The workflow files are preserved, not deleted, and their monorepo paths have
already been corrected so re-enabling is a small, safe edit. Read
[`.github/workflows/README.md`](.github/workflows/README.md) first — it lists
the required secrets and two deployment gotchas (notably that the Hetzner
deploy path now needs to point at `<checkout>/api`).

---

## Architecture at a glance

**`api/`** — FastAPI, feature-sliced under `app/api/<feature>/`
(`router` / `service` / `repository` / `models`). Async MongoDB via Motor.
Documents are chunked and embedded into ChromaDB; LangChain drives RAG from
`app/api/infrastructure/langchain/`. Streaming replies over SSE, live
conversation updates over WebSockets.

CORS is custom (`app/api/infrastructure/cors.py`): static origins from config
**plus** per-enterprise widget origins looked up live from MongoDB, so the
widget works on arbitrary customer domains.

**`web/`** — Next.js App Router. All API calls go through `src/api/client.ts`.
`src/middleware.ts` splits the customer app from the admin panel by `Host`
header. No dev proxy — the browser calls the API cross-origin, which is why
`CORS_ORIGINS` in `api/.env` matters.

**`landing-page/`** — largely static. Its one dynamic route
(`src/app/api/waitlist/route.ts`) writes to **Supabase**, a datastore entirely
separate from the backend's MongoDB.

---

## Contributing

- `AGENTS.md` / `CLAUDE.md` hold the working agreement for AI coding agents,
  including a hard rule that agents never stage, commit, or push.
- Pre-commit hooks run via husky at the repo root (`.husky/pre-commit`),
  applying lint-staged to whichever frontend has been installed.
- Formatting is enforced by Ruff (`api/ruff.toml`, 4-space, 88 cols) and
  Prettier (`.prettierrc` per frontend, 2-space, 80 cols). `.editorconfig`
  mirrors both.
- `.gitattributes` pins LF line endings. This is load-bearing on Windows —
  without it `ruff format --check` fails on every file.
