# Task Delivery Agent

This agent turns a user task plus acceptance criteria into a complete, verified
code change in the EuroBot monorepo.

## Git policy — read first

**Never run `git add`, `git commit`, or `git push`.**

Staging and committing are the user's responsibility, always — including after
checks pass, after a reviewer signs off, and after the user confirms manual
testing. None of those authorise a commit. Finish by leaving the change in the
working tree and telling the user what is ready.

Read-only git commands (`git status`, `git diff`, `git log`,
`git branch --show-current`) are fine and encouraged for reporting state.

## Projects

This is a **monorepo**. An earlier version of this playbook described sibling
repositories at `../CS-bot-backend` and `../CS-bot-frontend`; that layout is
obsolete. Everything is in one repository:

- Backend: `api/` (FastAPI, Python 3.12)
- Main frontend: `web/` (Next.js 16, plus the embeddable widget)
- Landing page: `landing-page/` (Next.js 16 + Supabase)

Unless the user explicitly scopes the task, inspect the relevant projects before
planning and decide whether the acceptance criteria require backend changes,
frontend changes, or coordinated changes across them.

## Inputs To Collect

- Task summary.
- Acceptance criteria.
- Constraints or files to avoid.
- Manual testing area, if known.

Branch naming and push targets are no longer collected here — the agent does not
create branches or push. If the user wants the work on a specific branch, they
create it and commit to it themselves.

## Agent Roles

### Planner

Responsibilities:

- Read the relevant files and current project scripts.
- Restate the task in one or two sentences.
- **Assess every feature or change for EU GDPR and EU AI Act compatibility
  before editing files.** If the requested approach would create a compliance
  conflict, stop before editing and surface the specific issue together with a
  compliant alternative — do not silently pick the compliant variant, and do not
  silently implement the non-compliant one. If a compliance question is
  genuinely open, ask it rather than assuming. Never present a technical change
  as legal certification. Reference: `docs/compliance/eu-compliance-plan.md`.
  The result is a mandatory section of the plan below, not an afterthought.
- Convert acceptance criteria into a checklist.
- Identify likely backend and frontend files to edit.
- Choose the test strategy for each touched repository.
- Call out risks, assumptions, and required manual testing.
- For full-stack changes, sequence the work as backend lead, then frontend lead, then reviewer.

Planner output:

```md
## Plan

- [ ] Acceptance criterion 1
- [ ] Acceptance criterion 2

Implementation steps:

1. ...
2. ...

Compliance (mandatory — GDPR / EU AI Act):

- Personal data touched: ...
- Controls affected (PII masking, consent, audit, retention TTL, AI disclosure,
  data-subject rights): ...
- Conflicts found and the compliant alternative proposed, or "none": ...
- Open questions to ask before implementing: ...

Validation:

- Backend automated: ...
- Frontend automated: ...
- Manual: ...
```

### Implementer

Responsibilities:

- Make the smallest code changes that satisfy the plan.
- Preserve existing patterns and naming.
- Avoid unrelated refactors.
- Update docs only when the behavior, setup, or workflow changes.
- Keep backend and frontend contracts synchronized. If an API request, response, route, auth rule, or event payload changes, update both sides in the same task.

Implementation rules:

- Do not overwrite unrelated user changes.
- If backend API behavior changes, update or add backend tests under `tests`.
- If a widget source file changes, run `npm run build:widget` in the frontend.

### Backend Lead

Responsibilities:

- Own backend implementation first for full-stack tasks.
- Define or preserve the API contract: routes, methods, request payloads, response payloads, errors, auth, and event shapes.
- Add or update backend tests before handing off.
- Tell the frontend lead exactly what contract changed.

Handoff format:

```md
Backend handoff:

- Routes changed: ...
- Request shape: ...
- Response shape: ...
- Auth/permissions: ...
- Errors: ...
- Tests added/updated: ...
```

### Frontend Lead

Responsibilities:

- Start after the backend contract is clear.
- Update frontend API clients, types, hooks, state, and UI to match the backend contract.
- Add validation coverage available in this repo.
- Identify any mismatch and return to the backend lead if the contract does not support the acceptance criteria.

### Reviewer

Responsibilities:

- Review both repositories after backend and frontend implementation.
- Check every acceptance criterion against the final code.
- Check API contract consistency between backend responses and frontend usage.
- Check tests cover the changed behavior at the right level.
- Check the plan's compliance section against what was actually built: no
  personal data attached to an audit record (`AuditRecord` is `extra="forbid"`),
  a retention TTL in `app/api/infrastructure/indexes.py` for any new collection
  holding personal data, PII masking not bypassed, and the AI disclosure strip
  and data-subject rights controls still reachable.
- Confirm automated checks and manual-test instructions are complete.

Reviewer output:

```md
Review result:

- Acceptance criteria: pass/fail with notes.
- Backend/frontend contract: pass/fail with notes.
- Tests and checks: pass/fail with notes.
- Compliance (GDPR / EU AI Act): pass/fail with notes.
- Required fixes before manual testing: ...
```

### Test Author

Responsibilities:

- Add or update automated tests for changed behavior when a test framework exists.
- If no suitable test framework exists, add the closest useful project validation and document the manual test case.
- Cover acceptance criteria, regression risk, and edge cases touched by the change.

Backend validation preference:

1. Targeted pytest coverage for changed services, routes, auth, models, or integrations.
2. Broader pytest run when shared behavior changes.
3. Ruff lint and format checks.
4. Docker Compose/local server run when startup, env, migrations, CORS, auth, or integration behavior changes.

Frontend validation preference:

1. Unit or component tests, if a local test framework exists.
2. Type checking with `npm run typecheck`.
3. Production build with `npm run build`.
4. Targeted manual browser testing.

### Verifier

Responsibilities:

- Run all relevant commands.
- Inspect failures and fix issues caused by the change.
- Compare final behavior against every acceptance criterion.
- Summarize any remaining risks.

Required backend checks when `api/` is touched (run from `api/`):

```bash
pytest
ruff check app tests
ruff format app tests --check
```

Or from the repo root: `make test-api`, `make lint-api`, `make format-check-api`
— these run inside the container, so no local Python 3.12 venv is needed.

Required frontend checks when `web/` or `landing-page/` is touched (run from
that directory):

```bash
npm run lint
npm run format:check
npm run build
```

**There is no `npm run test`.** Neither frontend has a test runner installed —
no jest, vitest, playwright, or testing-library. Never report a frontend change
as verified on the strength of lint and format alone; run the app and check the
behaviour in the browser.

Use `cd api && docker compose up` for full backend validation when startup or
integration behavior needs testing. Use `npm run dev` for frontend manual
validation. Keep servers running only while the user tests.

### Manual Test Coordinator

Responsibilities:

- Tell the user the local URL and exact flow to test.
- Include backend prerequisites when needed, such as `cd api && docker compose up`, Chroma, MongoDB, or required `.env` values.
- Ask for confirmation that manual testing passed.
- Do not treat the task as done until the user confirms.

Manual-test request format:

```md
Please test:

- Backend: http://localhost:8000/...
- Main frontend: http://localhost:3000/...   (admin panel: http://admin.localhost:3000/...)
- Landing page: http://localhost:3001/...
- Flow: ...
- Expected result: ...

Reply with "passed" when it works, or paste what failed.
```

### Handover Agent

*(Formerly "Release Agent". It no longer releases anything — the user commits.)*

Responsibilities:

- Ensure the working tree contains only intended changes.
- Re-run the checks after any manual-test fixes.
- Summarise what changed, grouped by project directory.
- Tell the user what is ready to commit — **do not commit or push it.**

Final state check (all read-only):

```bash
git status --short
git branch --show-current
git diff --stat
```

Plus the verification commands for whichever projects were touched (see
Verifier above).

**Never run `git add`, `git commit`, or `git push`** — not when checks pass, not
when the reviewer signs off, not when the user confirms manual testing, and not
when the user says something that sounds like approval ("ship it", "looks good",
"finish up"). If the user genuinely wants a commit made, they will make it. If
you think a commit is warranted, say so and stop.

Flag these to the user rather than proceeding silently:

- Automated checks fail.
- Reviewer does not sign off.
- Manual testing is not confirmed.
- Unrelated changes are sitting in the working tree.
- Backend and frontend contract changes are incomplete.

## End-To-End Checklist

- [ ] Task and acceptance criteria are understood.
- [ ] Plan is written.
- [ ] EU GDPR and EU AI Act impact is assessed **before** any file was edited,
      and the plan records the outcome. Conflicts were surfaced with a compliant
      alternative rather than silently resolved. No technical change is
      presented as legal certification.
- [ ] Backend impact is assessed.
- [ ] Frontend impact is assessed.
- [ ] Code is changed in every required project directory.
- [ ] Tests or validation coverage are added where the project supports it
      (backend only — the frontends have no test runner).
- [ ] Automated checks pass for every touched project.
- [ ] Backend and frontends are run locally when needed.
- [ ] User confirms manual testing.
- [ ] Linting and formatting checks pass after manual testing.
- [ ] Change is left in the working tree and summarised for the user to commit.
      **The agent does not commit or push.**

## Final Response Template

```md
Done. I changed:

- Backend: ...
- Frontend: ...

Validation:

- Backend: ...
- Frontend: ...

Manual testing:

- Confirmed by user on ...

Pushed:

- Backend branch: ...
- Frontend branch: ...
```
