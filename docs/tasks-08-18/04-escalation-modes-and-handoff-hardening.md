# Epic 04 — Escalation modes and handoff hardening - DONE

> **Sequence:** last. **Depends on epic 02** (per-language fallback messages) and
> **epic 03** (slash commands gone, popup exists to hide the human button in).
> **Decisions:** D1–D7, D15, D16 in `00-plan.md`. **Paths are repo-root relative.**

This is the original request. It has three parts: make human handoff optional,
make the "AI cannot answer" signal reliable, and harden the assignment flow.

---

## Part A — Escalation mode

### Why

EuroBot has exactly one behaviour when the AI cannot answer: propose a human
handoff. That is correct for an organisation with a staffed support desk and
wrong for one without — the visitor is offered a person who will never arrive,
and the ticket sits in a queue nobody reads.

There is no AI-only mode, no fallback message, no business-hours logic and no
email path anywhere in the codebase. Verified by grep: zero functional hits for
`business_hour`, `out_of_office`, `ai_only`, `auto_reply`, `email_fallback`.

### Design

Two new org settings in `api/app/api/enterprise_settings/models.py`:

- `escalation_mode: "human_handoff" | "ai_only"` — an enum rather than a boolean,
  so a future deferred-ticket or email-capture mode slots in without a migration.
  Defaults to `human_handoff`, which is today's behaviour.
- `fallback_messages: dict[str, str]` keyed by BCP-47 code from epic 02.

Validation on save: when the mode is `ai_only`, **every** enabled language must
have a non-empty fallback message (D3). This is the compliance gate — it makes a
dead-end structurally impossible, where the bot cannot answer and offers no route
onward. It also means enabling a new language while in AI-only mode blocks the
save until its message is filled in, which is intended: the settings screen puts
the language list and the message fields together for exactly that reason.

New `AnswerType.FALLBACK_NOTICE`, so the client renders the message as ordinary
assistant text without popping `web/src/components/chat/HandoffModal.tsx`.

### The refactor that makes this work

`api/app/api/conversation/chat_message_service.py` currently repeats the same
"send a handoff proposal" block **five times** in `stream_assistant_response`:

1. the live-support phrase match
2. the trial reply-cost limit being reached
3. RAG chain initialisation failure
4. an empty LLM response
5. the catch-all exception around the streaming loop

Each one hand-builds a `HANDOFF_PROPOSAL` event and, in four cases, saves a
message. Replace all five with a single `_unanswered_outcome(enterprise_id,
language)` helper returning `(content, response_type, answer_type)` after
consulting the org's escalation mode.

This is the highest-value change in the epic. Without it, the mode switch would
apply only to the path someone remembered to update, and an AI-only org would
still queue a ticket the first time the provider errored.

Note that paths 2, 3 and 5 are failure conditions, not "the AI does not know the
answer" — in AI-only mode the fallback message is still the right response, since
there is nobody to escalate to either way.

### Delivery

The fallback is **appended after** the AI's reply as a second assistant message
(D6), not substituted for it. The model's "I do not have that information" text
is often partially useful and has already been paid for.

Conversation status stays `bot`; the visitor can keep chatting.

### Hiding the human affordances

In AI-only mode:

- the popup's *Talk to a human* entry and the widget's disclosure-strip button
  are hidden
- `_is_live_support_request` routes to the fallback message instead of the queue

**Not** hidden, under any mode: the AI-disclosure strip (Art. 50(1) is
unconditional) and every data-rights control (D2 — a tenant cannot switch off
statutory rights).

The widget needs `escalation_mode` in `OrgSettingsPublicResponse` to know this,
alongside the language fields epic 02 adds.

### Flipping the switch on a live org

Drain, do not force-close (D7). Conversations already in `open` or `employee`
keep working normally until staff close them; only new escalations are
suppressed. No migration, no bulk update, nobody abandoned mid-conversation.

---

## Part B — Reliable "cannot answer" detection

### Why

Today the verdict comes from `RAGChain.determine_response_type`, which lowercases
the model's answer and substring-matches it against 25 hardcoded phrases —
`"i'm not sure"`, `"contact support"`, `"neturiu informacijos"` and so on. This
is fragile in three ways: the model paraphrases and the match is missed; the
list only covers English and Lithuanian, so epic 02's third language is
undetectable by construction; and phrases like `"contact support"` produce false
positives when the answer legitimately tells someone to contact support.

The prompt is written to induce those exact phrases, which is why it works at all
— including the instruction to say *"klientų aptarnavimo specialistas"* verbatim
in Lithuanian.

### Design

The model emits a leading verdict line before its answer — `[[ANSWERED]]` or
`[[NOT_ANSWERED]]` — and a small prefix buffer in the streaming loop strips it
before the first SSE chunk reaches the client.

Binary is deliberate. Answerability is one axis; "the visitor wants a human" is a
separate trigger (D5) handled by `_is_live_support_request` and the button. The
org's escalation mode decides what a `NOT_ANSWERED` verdict *becomes*.

**Why leading, not trailing (D16):** buffering a prefix is bounded and trivial —
hold the first chunk, strip the marker, emit the rest. Buffering a tail means
holding back a sliding window on every chunk in case the marker is starting, the
same class of problem the partial-`{Email_` guard in `api/app/api/pii/stream.py`
solves for placeholders. Leading also means the verdict is known before streaming
finishes.

**Degradation:** if the marker is absent or malformed, fall back to
`determine_response_type`. The substring list stops being the primary signal and
becomes a backstop, so a model that ignores the instruction degrades to today's
behaviour rather than to "always answered".

Internal mode keeps its existing downgrade: `not_answered` becomes `neutral`, so
staff conversations never propose a handoff.

Once the marker is primary, the Lithuanian specialist-phrase constraint in the
prompt is about tone rather than detection — but leave it, since removing it is
a separate change with its own risk.

### Cost

Zero extra LLM calls, negligible extra tokens. The alternative — a second
classifier call after streaming — was rejected for doubling per-turn cost on a
product that meters `usage_reply_cost` against a trial limit.

---

## Part C — Assignment hardening

Four gaps, all verified in the current code rather than hypothesised.

### C1 — Admins cannot reply

`api/app/api/conversation/router.py`, the employee-message endpoint, hard-requires
`conversation.assigned_employee_id == current_user.id`. An admin cannot reply to
any chat unless it is assigned to them personally. This directly contradicts the
intended rule that admins can reply anywhere.

Fix: allow `ADMIN` and `OWNER` within the same enterprise. **Assignment is left
untouched** (D15) — an admin's reply does not claim the ticket and does not steal
it from the assigned employee. The reply posts as `role=employee` with the
admin's own identity.

### C2 — No reassign path, and no UI for the endpoint that exists

`POST /conversations/{id}/assign-to` exists, is `require_admin`, is thoroughly
tested (`TestConversationAssignTo` covers nine cases) — and has **no client** in
`web/src/api/conversations.ts`, which only exposes `assign`, `unassign`, `close`
and `open`. It is unreachable from the product.

Worse, there is no reassign path at all: `assign()` requires `status == open`,
and `unassign()` requires the caller to *be* the assignee. So a ticket assigned
to an employee who has gone home cannot be moved by anyone.

Fix: allow admins to force-unassign or reassign any conversation in their
enterprise regardless of current assignee, and wire an assignee dropdown in
`web/src/components/admin/OrgConversationsView.tsx`, which already computes
`isAdmin` for its scope selector.

Keep the existing employee rules intact: an employee may still only self-assign
an open ticket and unassign themselves.

The unassign path already injects a visitor-facing system message ("This
specialist is no longer available…") — an admin-initiated reassign should not
emit that when the ticket goes straight to another agent.

### C3 — Assignment race

`ConversationService.assign()` reads the conversation, checks
`assigned_employee_id`, then writes. Two agents clicking *Assign* at the same
moment both pass the check and the second write wins silently.

Fix: move the guard into the update itself in
`api/app/api/conversation/conversation_repository.py` — a conditional
`update_one` filtering on `status == "open"` and `assigned_employee_id` absent —
and return 409 when it matches nothing. The existing 409 tests keep passing; add
a concurrent-assign test asserting exactly one winner.

### C4 — Assignment is not audited

`AuditAction` covers document operations, conversation reads and deletes, PII
rehydration, logins, consent, exports, erasure and cross-tenant denials — but not
assignment. Who was given access to which customer's conversation, and when, is
exactly the sort of question an audit log exists to answer.

Add `conversation.assign`, `conversation.unassign`, `conversation.reassign` and
record them through the existing `audit.record_safe`. `AuditRecord` has
`extra="forbid"`, which mechanically prevents message text or customer emails
from being attached.

### C5 — Notifications exist but nothing renders them

`api/app/api/notifications/` is complete: `new_ticket` fans out to all staff on
escalation, `assigned` goes to the assignee, `new_message` goes to the assignee
on a customer reply. All three are persisted and broadcast on the enterprise
WebSocket. There is no `notificationsApi` anywhere in `web/src`, and
`useOrgConversationEvents.ts` handles only `conversation_upsert`, ignoring the
`notification` event it already receives.

Meanwhile `AdminDashboard.tsx` polls every 60 seconds counting `status=open` to
render a "waiting" badge.

Fix: add the API client, consume the `notification` event on the existing socket,
render a notification list and unread badge, and delete the poll.

---

## Acceptance criteria

- All five unanswered paths produce `FALLBACK_NOTICE` in AI-only mode and
  `HANDOFF_PROPOSAL` in handoff mode, driven by one shared helper.
- AI-only cannot be saved with any enabled language missing a fallback message.
- Flipping to AI-only leaves existing `open` and `employee` conversations
  reachable by staff.
- In AI-only mode no human affordance is visible; the AI-disclosure strip and all
  rights controls still are.
- The verdict marker never appears in client output; an absent marker falls back
  to the substring heuristic; internal mode still downgrades to `neutral`.
- An admin can reply to an unassigned and an other-assigned conversation without
  changing its assignment; an admin can reassign any ticket; an employee still
  cannot assign to others.
- Concurrent assign yields one 200 and one 409.
- Assign, unassign and reassign appear in the audit chain and verification passes.
- Notifications render from the WebSocket; the 60-second poll is gone.
- Extend `api/tests/conversation/test_router.py` (`TestConversationAssign`,
  `TestConversationAssignTo`, `TestEmployeeMessagePermissions`) rather than
  adding parallel suites.
