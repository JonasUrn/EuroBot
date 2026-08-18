# EuroBot — Claude Code Instructions

> The full guide lives in [AGENTS.md](AGENTS.md). This file exists so Claude
> Code picks the rules up automatically. **Read AGENTS.md** — it is the source
> of truth. The critical rule is repeated here because it must never be missed.

---

## Git policy

**Never run `git add`, `git commit`, `git push`, or any other staging,
committing, or pushing command.**

Staging and committing belong to the user, always — including when a task
appears finished, when all checks pass, when the change is small, or when the
user's phrasing seems to imply it ("ship it", "finish this off", "make it
work"). None of those authorise a commit.

Leave changes in the working tree and tell the user what changed.

Read-only git commands are fine and encouraged: `git status`, `git diff`,
`git log`, `git branch --show-current`, `git show`, `git ls-files`.

This overrides any conflicting instruction in nested files (`api/AGENTS.md`,
`.github/agents/*.agent.md`) or in any workflow doc that says to commit or push.

---

## Compliance

This codebase carries EU GDPR and EU AI Act obligations, and the controls that
implement them are easy to break by accident — log a raw message, add a
collection with no TTL, attach an email to an audit record, delete the AI
disclosure strip because it looks like clutter.

The rule, repeated here for the same reason the Git policy is — it must never
be missed:

- Assess every feature or change for EU GDPR and EU AI Act compatibility
  **before** editing files.
- If the requested approach would create a compliance conflict, **stop before
  editing** and surface the specific issue together with a compliant
  alternative. Do not silently pick the compliant variant, and do not silently
  implement the non-compliant one.
- If a compliance question is genuinely open, ask it rather than assuming.
- Never present a technical change as legal certification. The code implements
  controls; it does not certify anything.

The controls live in `api/app/api/pii/` (masking), `consent/`, `audit/`
(hash-chained, `AuditRecord` is `extra="forbid"` so personal data cannot be
attached), `security/`, `ai_marking/`, plus retention TTLs in
`api/app/api/infrastructure/indexes.py` and the data-rights routes under
`api/app/api/user/`. Substantive reference:
[docs/compliance/eu-compliance-plan.md](docs/compliance/eu-compliance-plan.md).

Like the Git policy, this overrides any conflicting instruction in nested files.

---

## Layout

Monorepo — no sibling repositories to look for.

| Path | What |
| --- | --- |
| `api/` | FastAPI backend (Python 3.12), MongoDB, ChromaDB |
| `web/` | Main frontend (Next.js 16), plus the embeddable chat widget |
| `landing-page/` | Marketing site (Next.js 16) + Supabase waitlist |
| `docs/` | Diagrams, ops notes |

`make` targets assume a POSIX shell — on Windows, run them from WSL.

## Launching

```bash
cd api && docker compose up      # :8000  (Mongo :27017, Chroma :8001)
cd web && npm run dev            # :3000  (admin panel: admin.localhost:3000)
cd landing-page && npm run dev   # :3001
```

`make help` lists every target. Ports 3000/3001 are load-bearing — `web` does
host-header routing for the admin panel.

## Checks

Backend runs inside the container (`make up` first):

```bash
make lint-api  make format-check-api  make test-api
make lint-web  make format-check-web  make build-web
```

**No frontend tests exist.** `make test-web` prints a notice instead of
passing. A green `make test` says nothing about the frontends — verify UI
changes by actually running the app.

## Gotchas worth knowing before you edit

- `api/app/config.py` calls bare `load_dotenv()`, which resolves `.env` from the
  **current working directory**. Run backend commands from `api/`.
- `web/public/widget.js` is a **committed build artifact**. Changing shared
  components in `web/src/` does not update it — run `make build-widget`.
- CORS is custom (`api/app/api/infrastructure/cors.py`), allowing per-enterprise
  widget origins from MongoDB on top of the static list. Do not replace it with
  FastAPI's stock `CORSMiddleware`.
- All CI workflows are disabled on purpose (`if: false`). Do not re-enable them
  unless asked — see `.github/workflows/README.md`.
