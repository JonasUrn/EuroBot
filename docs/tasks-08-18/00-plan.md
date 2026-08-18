# Escalation modes, multilanguage replies, rights UI, and agent compliance rules

> **Status:** planned, not implemented. Written 2026-08-18 in a grilling
> session; every decision below was confirmed by the user, not assumed.
>
> **To resume:** open a new chat and point it at this file. Workstreams are
> sequenced 1 -> 2 -> 3 -> 4; each still needs to be split into its own epic
> doc in this directory (`01-`..`04-`), following the
> `docs/compliance/jira-tasks.md` convention.
>
> All file paths in this document are relative to the repository root.

## Context

Today EuroBot has exactly one behaviour when the AI cannot answer: propose a
human handoff. Three unrelated heuristics decide this, and every organisation
gets the same outcome whether or not they staff a support desk. Organisations
that run AI-only need a way to end the exchange gracefully instead of queueing a
ticket nobody will pick up.

While scoping that, four adjacent problems surfaced and were folded in:

1. **Agent instruction files carry no compliance rule.** Only the root
   `AGENTS.md` mentions GDPR / EU AI Act (item 2 of `## Working style`). The
   other eight agent-facing files have none, and the declared precedence between
   them is scoped to Git policy only.
2. **Language is half-built.** `default_language` is an English/Lithuanian enum,
   keys are long names stored in the DB, both system prompts hardcode
   *"Supported answer languages are English and Lithuanian only"*, and a visitor
   cannot choose. `OrgSettingsRepository.get_all` does not project
   `default_language`, so the widget's Lithuanian copy has never activated.
3. **GDPR rights are reachable only by typing slash commands.** `/mydata` and
   `/deletemydata` are the sole route for an anonymous widget visitor; logged-in
   web-app users and staff have no UI path at all.
4. **Handoff assignment has real gaps** — verified, not hypothetical: admins
   cannot reply to a chat they are not assigned to, there is no reassign path,
   `assign()` has a read-then-write race, assignment is not audited, and the
   fully-built notifications API has zero frontend consumers.

Outcome: four sequenced workstreams, each documented as an epic in
`docs/tasks-08-18/`, following the existing `docs/compliance/jira-tasks.md`
convention (epic → numbered tasks → acceptance criteria → ` - DONE` marker,
which `AGENTS.md` item 8 already references).

---

## Decisions made during grilling

Recorded here and mirrored into each task doc, so the reasoning is not lost.

| # | Decision | Rationale |
|---|---|---|
| D1 | AI-only mode sends a **static org-authored message**; no ticket, no email, no deferred queue | Smallest surface that solves the stated problem; no outbound-email infra exists |
| D2 | In AI-only mode all **human** escape hatches are hidden; **GDPR rights and the AI-disclosure strip stay** | A tenant switching off statutory rights is not defensible under Art. 12(2); Art. 50(1) disclosure is unconditional |
| D3 | Saving AI-only mode **requires a non-empty fallback message for every enabled language** | Prevents a dead-end where the bot cannot answer and offers no route onward |
| D4 | Answerability comes from a **binary LLM verdict** (`answered` / `not_answered`), replacing the 25-phrase substring list | Language-independent; the substring list cannot survive a third language |
| D5 | An explicit human request stays a **separate trigger** (regex path) | "Connect me to a person" is user intent, not an answerability judgment |
| D6 | Fallback text is **appended after** the AI reply, as a second assistant message | Keeps the partially-useful answer and the tokens already spent |
| D7 | Flipping to AI-only **drains** existing tickets; only new escalations are blocked | No customer abandoned mid-conversation |
| D8 | Languages keyed by **BCP-47 codes** in a registry module; legacy `"english"`/`"lithuanian"` DB values normalised at read time | Repo has no migration system; read-time defaults are its established pattern |
| D9 | **No query translation, no UI translation.** Language governs assistant reply language only | Dropped after review — translation doubled latency and cost for marginal recall |
| D10 | Selected language is a **field on the conversation**, set from the org default at creation | Survives reload, naturally scoped "from this point on", and the inbox already renders the conversation object so the employee sees it free |
| D11 | Registry ships **EN + LT only**; adding a language is a code change (registry entry + string catalog, test-enforced) | Matches "for now LT and EN, easy to extend from a connector in code"; guarantees no English leakage into rights-bearing copy |
| D12 | Language picker renders **only when 2+ languages are enabled** | Single-language installs see no change |
| D13 | `/human`, `/mydata`, `/deletemydata` are **removed**; all three become buttons in a settings popup | Discoverable, and kills the untranslated-legal-copy problem outright |
| D14 | Settings popup ships in **widget, customer web chat, and staff profile**; language picker is customer-only | Staff are data subjects too and currently have no rights UI |
| D15 | Admin replying to a chat they do not own **leaves assignment untouched** | Matches "admins can reply to any message in any chat" literally; no silent ticket theft |
| D16 | Verdict transported as a **leading sentinel line**, stripped before the SSE emit, with the existing substring heuristic as a degradation backstop | Zero extra latency or cost; buffering a prefix is far safer than buffering a tail |

### Open assumption to confirm during implementation

"Move `/human` to a button" is implemented as: the gear popup gains a **Talk to a
human** entry, **and** the existing prominent button in the widget disclosure
strip ([`WidgetShell.tsx:379-387`](web/src/widget/WidgetShell.tsx#L379-L387)) is
kept. Both hide in AI-only mode. If you want the strip button gone, say so — it
is a one-line change.

### Compliance note (surfaced per the new rule, not resolved silently)

You chose no UI translation. That means a visitor whose language is neither EN
nor LT reads English button labels — including *Delete my data* — while the
bot's own messages are correctly localised. This is weaker than the
slash-command status quo would have been with mandatory catalogs, but it is a
deliberate product decision and is recorded as such. Nothing in this plan is a
legal certification.

---

## Workstream 1 — Agent compliance instructions

**Doc:** `docs/tasks-08-18/01-agent-compliance-instructions.md`
**Depends on:** nothing. Ship first.

Propagate the GDPR + EU AI Act rule from root `AGENTS.md` into all nine
agent-facing files, and generalise the precedence clause.

Files, with the insertion point identified for each:

- [AGENTS.md](AGENTS.md) — tighten item 2 of `## Working style`; point at
  `docs/compliance/eu-compliance-plan.md` as the substantive reference; broaden
  the precedence clause at lines 38-39 beyond Git policy; add the `consent/`,
  `pii/`, `audit/`, `security/`, `ai_marking/` slices to `## Architecture notes`
- [CLAUDE.md](CLAUDE.md) — new `## Compliance` section between `## Git policy`
  and `## Layout`, mirroring the file's own "repeated because it must never be
  missed" logic
- [api/AGENTS.md](api/AGENTS.md) — new step 2 in `## Default workflow`
- [.github/copilot-instructions.md](.github/copilot-instructions.md) — gate step
  in `Preferred sequence for full-stack work`, plus a `## Key repository
  conventions` bullet
- [.github/agents/backend-lead.agent.md](.github/agents/backend-lead.agent.md),
  [frontend-lead.agent.md](.github/agents/frontend-lead.agent.md) — a `Rules:`
  bullet and a `Compliance impact:` line in each handoff template
- [.github/agents/full-stack-delivery.agent.md](.github/agents/full-stack-delivery.agent.md) — gate in step 2, check in step 5
- [.github/agents/reviewer.agent.md](.github/agents/reviewer.agent.md) — add to
  the `Focus on…` list and the `Review result:` template
- [api/.agents/task-delivery-agent.md](api/.agents/task-delivery-agent.md) —
  mandatory plan section under `### Planner` / `## Plan`, plus `### Reviewer` and
  `## End-To-End Checklist`

Rule wording, consistent everywhere: assess for GDPR and EU AI Act compatibility
**before** editing; if the requested approach creates a conflict, stop and
surface the specific issue together with a compliant alternative; never present a
technical change as legal certification.

---

## Workstream 2 — Multilanguage assistant replies

**Doc:** `docs/tasks-08-18/02-multilanguage-assistant-replies.md`
**Depends on:** nothing. Blocks 3 and 4.

### Backend

- **New** `api/app/api/infrastructure/languages.py` — `LANGUAGE_REGISTRY`
  mapping BCP-47 code → English name, native name, Intl locale. Ships `en`, `lt`.
  `normalize_language()` maps legacy `"english"`/`"lithuanian"` → `"en"`/`"lt"`.
  Extends the existing two-function
  [language.py](api/app/api/infrastructure/language.py) rather than replacing it.
- **String catalogs** keyed by code, one per language, covering greeting,
  handoff copy, "no documentation yet", and "specialist no longer available".
  Replaces `GREETING_MESSAGES_BY_LANGUAGE`,
  `NO_DOCUMENTS_RESPONSE_BY_LANGUAGE`, `HANDOFF_MESSAGES_BY_LANGUAGE` in
  [langchain/config.py](api/app/api/infrastructure/langchain/config.py) and
  [chat_message_service.py:56-66](api/app/api/conversation/chat_message_service.py#L56-L66).
  A test asserts every registry code has a complete catalog.
- **Org settings** ([enterprise_settings/models.py](api/app/api/enterprise_settings/models.py)):
  add `enabled_languages: list[str]` (max 10) and change `default_language` to a
  registry-validated code. Validator: default must be a member of the enabled
  list. Follow the seven-step pattern the reference-docs settings established —
  model, `create()` doc, `update_settings()`, `_to_response()` read-time default,
  router, consumers, `tests/enterprise_settings/steps.py` builder.
- **Conversation** ([conversation_models.py](api/app/api/conversation/conversation_models.py)):
  add `language: str`, seeded from the org default at creation. New
  `PATCH /conversations/{id}/language` (owner of the conversation only,
  validated against the org's enabled list). Returned in `ConversationResponse`
  so the inbox row and reply pane show it to the employee with no extra call.
- **Resolution order** in
  [`_response_language_for`](api/app/api/conversation/chat_message_service.py#L728-L740):
  conversation language → explicit in-message request → org default →
  detect-from-text (unchanged last resort).
- **Prompts** — both `SYSTEM_PROMPT` and `INTERNAL_SYSTEM_PROMPT` take the
  allowed-language list from the registry instead of the hardcoded *"English and
  Lithuanian only"*. Without this, a third language silently fails at the prompt
  layer even once the registry exists.
- **Retrieval unchanged.** `text-embedding-3-small` handles cross-language
  matching; no translation call, no new usage counter.
- **Fix on the way through:** add `default_language` (and the new fields) to the
  `get_all` projection in
  [enterprise_settings/repository.py:26](api/app/api/enterprise_settings/repository.py#L26).

### Frontend

- Extend `OrgSettings` in [orgSettings.ts](web/src/api/orgSettings.ts) — it is
  currently out of sync with the Pydantic model, missing `logo` and all three
  `allow_*_reference_docs` fields.
- Language section on the settings screen (admin only): enabled-language
  multi-select from the registry, default-language select.
- `language` surfaced on the conversation type and rendered as a badge in
  [OrgConversationsView.tsx](web/src/components/admin/OrgConversationsView.tsx).
- No UI copy translation anywhere.

---

## Workstream 3 — Rights and settings popup, slash commands removed

**Doc:** `docs/tasks-08-18/03-rights-and-settings-popup.md`
**Depends on:** 2 (for the language picker).

### Backend

Delete `COMMAND_HUMAN`, `COMMAND_MY_DATA`, `COMMAND_DELETE_MY_DATA`,
`DATA_EXPORT_MESSAGES_BY_LANGUAGE`, `DATA_ERASURE_MESSAGES_BY_LANGUAGE`,
`_match_command`, `_handle_command` and the command interception block at
[chat_message_service.py:252-262](api/app/api/conversation/chat_message_service.py#L252-L262).
Retire `AnswerType.DATA_EXPORT_OFFER` / `DATA_ERASURE_OFFER` and the
`AuditAction.RIGHTS_COMMAND` emission. Remove
`api/tests/conversation/test_rights_commands.py`.

The `/users/me/export`, `/users/me/data/erasure-token` and `/users/me/data`
endpoints are untouched — they were always where the work happened.

**Human request** loses its command route but keeps the regex path
(`_is_live_support_request`) and gains an explicit button that calls the existing
`POST /conversations/{id}/open`.

### Frontend — one shared popup, three mounts

New `web/src/components/settings/UserSettingsPopover.tsx`, containing: language
picker (customer surfaces only, rendered only when 2+ languages enabled), *Talk
to a human* (hidden in AI-only mode), *Download my data*, *Delete my data* with
the existing confirm flow, and *Remember chats* (widget only).

Mounts:
- **Widget** — gear icon in the header; replaces the inline rights row at
  [WidgetShell.tsx:481-497](web/src/widget/WidgetShell.tsx#L481-L497). Export
  keeps the Art. 50(2) `ai_disclosure` preamble it already injects.
- **Customer web chat** — off [Sidebar.tsx](web/src/components/sidebar/Sidebar.tsx),
  which today has only logout. These users currently have no rights UI at all.
- **Staff profile** — [AdminDashboard.tsx](web/src/components/admin/AdminDashboard.tsx),
  rights only, no language picker.

Rebuild the widget bundle (`make build-widget`) — [web/public/widget.js](web/public/widget.js)
is a committed artifact and does not update from `web/src/` changes alone.

---

## Workstream 4 — Escalation modes and handoff hardening

**Doc:** `docs/tasks-08-18/04-escalation-modes-and-handoff-hardening.md`
**Depends on:** 2 (per-language fallback), 3 (command removal).

### 4a. Escalation mode

- Org settings gain `escalation_mode: "human_handoff" | "ai_only"` (enum, room
  for a future deferred-ticket mode) and
  `fallback_messages: dict[str, str]` keyed by language code. Save validation:
  when mode is `ai_only`, every enabled language must have a non-empty message.
- **New `AnswerType.FALLBACK_NOTICE`** so the client renders the message without
  popping [HandoffModal](web/src/components/chat/HandoffModal.tsx).
- **Centralise the five duplicated handoff blocks.** Today
  [chat_message_service.py](api/app/api/conversation/chat_message_service.py)
  repeats the same "send handoff proposal" shape at lines 368, 392, 422, 468 and
  592 (live-support phrase, reply-limit reached, RAG init failure, empty
  response, streaming exception). Replace all five with one
  `_unanswered_outcome(enterprise_id, language)` helper that consults the org's
  escalation mode and returns `(content, response_type, answer_type)`. This is
  the single change that makes the mode switch apply everywhere rather than in
  the happy path only.
- **Drain semantics (D7):** conversations already in `open` or `employee` keep
  working after the flip; only new escalations are suppressed. No migration.
- Widget hides *Talk to a human* and the disclosure-strip button in AI-only
  mode; `_is_live_support_request` routes to the fallback instead of the queue.
  The AI-disclosure strip and all rights controls stay visible.

### 4b. Reliable detection (D4, D5, D16)

- Prompt instructs the model to emit a leading verdict line
  (`[[ANSWERED]]` / `[[NOT_ANSWERED]]`) before its answer.
- A small prefix buffer in the streaming loop strips it before the first SSE
  emit — same class of problem as the partial-`{Email_` guard already solved in
  [pii/stream.py](api/app/api/pii/stream.py), but on a prefix, which is strictly
  easier than the tail case.
- If the marker is absent or malformed, fall back to the existing
  [`determine_response_type`](api/app/api/infrastructure/langchain/rag_chain.py#L266-L300)
  substring list. It stops being the primary signal and becomes a backstop.
- Internal mode keeps its existing `not_answered → neutral` downgrade.

### 4c. Assignment hardening (all four confirmed gaps)

- **Admin reply to any chat** — [router.py:301-327](api/app/api/conversation/router.py#L301-L327)
  currently hard-requires `assigned_employee_id == current_user.id`, so an admin
  cannot reply at all unless assigned to themselves. Allow ADMIN/OWNER within the
  same enterprise. Assignment is left untouched (D15).
- **Admin reassign + UI** — `POST /conversations/{id}/assign-to` exists but has
  no client in [conversations.ts](web/src/api/conversations.ts), and there is no
  reassign path at all (`assign` demands `status=open`; `unassign` demands you
  are the assignee). Allow admins to force-reassign or unassign any ticket, and
  wire the assignee dropdown in
  [OrgConversationsView.tsx](web/src/components/admin/OrgConversationsView.tsx).
- **Assignment race** — [`assign()`](api/app/api/conversation/conversation_service.py#L305-L348)
  reads then writes, so two agents clicking simultaneously both pass the
  "already assigned" check. Move the guard into a conditional `update_one` filter
  in [conversation_repository.py:111-122](api/app/api/conversation/conversation_repository.py#L111-L122)
  and return 409 when it matches nothing.
- **Audit** — add `conversation.assign`, `conversation.unassign`,
  `conversation.reassign` to `AuditAction` and record them via the existing
  `audit.record_safe`. Every other sensitive action is already chained; these are
  the outliers. `extra="forbid"` on `AuditRecord` keeps personal data out.
- **Notifications UI** — the API (`new_ticket` / `new_message` / `assigned`) is
  complete with zero consumers. Add `notificationsApi` in `web/src/api/`, consume
  the `notification` event already broadcast on the org WebSocket in
  [useOrgConversationEvents.ts](web/src/hooks/useOrgConversationEvents.ts), and
  drop the 60-second poll at
  [AdminDashboard.tsx:151](web/src/components/admin/AdminDashboard.tsx#L151).

---

## Verification

Backend runs in the container — `make up` first, and run backend commands from
`api/` because `config.py` calls bare `load_dotenv()` against the cwd.

```bash
make lint-api  make format-check-api  make test-api
make lint-web  make format-check-web  make build-web
make build-widget      # required: web/public/widget.js is a committed artifact
```

New backend tests:
- Registry: every code has a complete string catalog; legacy `"english"` /
  `"lithuanian"` values normalise to `en` / `lt`
- Settings: default language must be in the enabled list; AI-only mode cannot be
  saved with a missing fallback message for any enabled language
- Escalation: all five unanswered paths produce `FALLBACK_NOTICE` in AI-only mode
  and `HANDOFF_PROPOSAL` in handoff mode; existing `open`/`employee`
  conversations still reach a human after a flip to AI-only
- Detection: leading marker parsed and stripped from the stream; absent marker
  falls back to the substring heuristic; the marker never reaches the client
- Assignment: admin can reply to an unassigned and an other-assigned chat;
  assignment is left untouched; concurrent assign yields exactly one winner;
  admin reassign works, employee reassign of another's ticket 403s; audit records
  written
- Extend `api/tests/conversation/test_router.py` (`TestConversationAssign`,
  `TestConversationAssignTo`, `TestEmployeeMessagePermissions`) rather than
  adding parallel suites

**There are no frontend tests** — `make test-web` prints a notice. Verify the UI
by running it:

1. `cd api && docker compose up`, `cd web && npm run dev`
2. Admin panel at `admin.localhost:3000`; org settings at
   `localhost:3000/[organization_id]/admin`
3. Enable both languages, set a fallback message for each, switch to AI-only.
   Open [web/public/test-widget.html](web/public/test-widget.html): confirm the
   picker appears, the bot answers in the picked language from that point on, an
   unanswerable question yields the AI reply followed by the fallback, and no
   human affordance is visible while rights controls still are.
4. Switch back to handoff mode and confirm the same question queues a ticket,
   the employee sees the conversation language, an admin can reply without being
   assigned, and an admin can reassign it.
