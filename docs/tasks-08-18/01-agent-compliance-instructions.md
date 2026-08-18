# Epic 01 — Compliance rules across the agent instruction infrastructure - DONE

> **Sequence:** first. Depends on nothing, blocks nothing. Ship independently.
> **Decisions:** see `00-plan.md`. **Paths are repo-root relative.**

## Why

Every EuroBot change now lands in a codebase carrying GDPR and EU AI Act
obligations — PII masking, consent records, a hash-chained audit log, retention
TTLs, Art. 50 AI disclosure, in-product data-subject rights. An agent that does
not know those exist will cheerfully break them: log a raw message, add a
collection with no TTL, store an email in an audit record, or remove the AI
disclosure strip because it looks like clutter.

Today exactly one file warns about this. Root `AGENTS.md`, item 2 of
`## Working style`, says to assess changes for GDPR and AI Act compatibility and
to surface conflicts before editing. A grep across the whole instruction
infrastructure returns that one hit. The other eight agent-facing files —
including `CLAUDE.md`, which is what Claude Code actually loads automatically —
say nothing.

There is a second, subtler problem. The precedence language in these files is
scoped to Git policy only: *"This policy overrides conflicting Git-authorization
language in nested files."* Nothing establishes that a root-level rule on any
**other** topic outranks a nested file. So a compliance rule added to the root
can legitimately be read as not binding on `api/AGENTS.md` or the Copilot
sub-agents. That gap has to close at the same time, or the propagation is
cosmetic.

## Scope

Nine files. For each, the rule goes where that file's own logic says important
things go — not appended at the bottom.

### Root `AGENTS.md`

The rule already exists here; it needs strengthening rather than adding.

- Tighten item 2 of `## Working style` so it names the artefacts an agent must
  check against, not just the regulations in the abstract.
- Point at `docs/compliance/eu-compliance-plan.md` as the substantive reference.
  Today the root file mentions `docs/compliance/jira-tasks.md` only, and only
  for the ` - DONE` bookkeeping convention in item 8 — so an agent reading the
  root file learns the tracking format but not the actual requirements.
- **Generalise the precedence clause** at lines 38-39 from "Git-authorization
  language" to conflicting instructions on any topic, with Git policy and
  compliance called out as the two rules that must never be diluted downstream.
- Add the compliance-bearing slices to `## Architecture notes`: `consent/`,
  `pii/`, `audit/`, `security/`, `ai_marking/`. An agent reading only the root
  file currently has no idea these packages exist, which is how you get a second
  parallel implementation of PII handling.

### `CLAUDE.md`

New `## Compliance` section between `## Git policy` and `## Layout`, separated by
the same `---` rule the file already uses. This file explicitly justifies
duplicating one rule from `AGENTS.md` because "it must never be missed" — the
compliance rule qualifies on the same grounds, and this is the file Claude Code
loads without being asked.

### `api/AGENTS.md`

New step 2 in `## Default workflow`, between "Clarify the task, acceptance
criteria, and constraints" and "Produce a short implementation plan". Placing it
before the plan step is deliberate: the assessment has to shape the plan, not
audit it afterwards.

Worth adding here specifically, because these are backend-only traps: audit
records forbid extra fields on purpose (`extra="forbid"` on `AuditRecord` makes
attaching personal data a validation error), new collections holding personal
data need a TTL entry in `api/app/api/infrastructure/indexes.py`, and the audit
and incident collections deliberately have **no** TTL.

### `.github/copilot-instructions.md`

Two insertions:

- A gate step at the head of `Preferred sequence for full-stack work`, before
  "Backend lead defines and implements the backend/API contract first".
- A bullet under `## Key repository conventions`, next to the existing "Keep
  role/permission checks explicit at router boundaries" — same category of rule,
  same place a reader looks for it.

### `.github/agents/backend-lead.agent.md` and `frontend-lead.agent.md`

A bullet in each `Rules:` block, plus a `Compliance impact:` line added to each
handoff template. The handoff line matters more than the rule: it forces the
assessment to become a visible artefact the reviewer can check, instead of
something the agent silently decided it had done.

Frontend-lead's version should name the surfaces it actually owns — the AI
disclosure strip, the Art. 13 collection notice, the consent-gated "Remember
chats" toggle, and the data export's Art. 50(2) preamble. All of those live in
`web/`, and `web/` has no agent instruction file of its own.

### `.github/agents/full-stack-delivery.agent.md`

A gate in step 2 ("Create a concise plan from the task and acceptance criteria")
and a corresponding check in step 5, the reviewer phase, alongside "Check every
touched project against the original acceptance criteria".

### `.github/agents/reviewer.agent.md`

Add to the `Focus on…` list, which currently reads "correctness, missing
acceptance criteria, backend/frontend contract mismatches, auth/permission
mistakes, regressions, and missing tests" — compliance belongs in exactly that
enumeration. Add a matching line to the `Review result:` template so it cannot
be skipped silently.

### `api/.agents/task-delivery-agent.md`

Four touch points, because this file drives a multi-role pipeline:
`### Planner` and `## Plan` get a mandatory compliance section in the plan
output; `### Reviewer` gets the check; `## End-To-End Checklist` gets the line.

## Rule wording

Keep it identical across files so it reads as one rule rather than eight
paraphrases. Substance:

- Assess every feature or change for EU GDPR and EU AI Act compatibility
  **before** editing files.
- If the requested approach would create a compliance conflict, **stop before
  editing** and surface the specific issue together with a compliant
  alternative. Do not silently pick the compliant variant, and do not silently
  implement the non-compliant one.
- If a compliance question is genuinely open, ask it rather than assuming.
- Never present a technical change as legal certification. The code implements
  controls; it does not certify anything.

Per-file additions on top of that core are fine and encouraged — the backend and
frontend leads should name their own traps — but the four sentences above stay
verbatim.

## Acceptance criteria

- `grep -ril "AI Act" AGENTS.md CLAUDE.md api/AGENTS.md .github/copilot-instructions.md .github/agents/ api/.agents/`
  returns all nine files.
- The root precedence clause covers instructions on any topic, not only Git.
- Root `## Architecture notes` names `consent/`, `pii/`, `audit/`, `security/`
  and `ai_marking/`.
- Both Copilot lead agents emit a `Compliance impact:` line in their handoff.
- The reviewer agent and the task-delivery checklist both contain a compliance
  check.
- No behavioural code changed; `make lint-api` and `make lint-web` unaffected.

## Explicitly out of scope

Creating `web/AGENTS.md` and `landing-page/AGENTS.md`. Both are real gaps —
`web/` holds every user-facing compliance surface, and
`landing-page/src/app/api/waitlist/route.ts` writes personal data to Supabase,
outside every retention TTL, audit chain and erasure cascade in this repo. That
Supabase gap in particular deserves its own investigation and is noted in
`docs/compliance/jira-tasks.md` under known gaps. Not folded in here because it
is a data-protection question, not a documentation one.
