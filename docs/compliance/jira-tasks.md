# EU Compliance — Jira Task Breakdown

Sizeable, agent-scoped tasks derived from
[eu-compliance-plan.md](eu-compliance-plan.md). Each task is intended to be
picked up whole by a coding agent — not atomized. Ordered by the suggested
sequencing.

Legend: **BE** = backend acceptance criteria · **FE** = frontend acceptance
criteria · **End result** = observable outcome · **OQ** = open questions ·
**OOS** = out of scope.

---

## EPIC A — Phase 0: High-risk quick wins

### TASK A1 — Enforce server-side tenant isolation on vector search - DONE

- Fixes the live cross-tenant leak in `rag_chain.py` and the silent
  answer-quality bug (top-k applied before tenant filter).

**BE**
- Vector retrieval applies `enterprise_id` (and `internal_use_only`) as a
  server-side Chroma `where` filter *before* similarity scoring, not as a
  post-search Python filter.
- `enterprise_id` is a required parameter through `RAGChain.astream()` and
  the retriever construction path — no `None` default, no silent fall-through.
- If retrieval is ever called without a valid `enterprise_id`, the request
  raises/aborts rather than searching all tenants.
- A defence-in-depth assertion remains: any returned chunk whose
  `enterprise_id` mismatches drops the whole result set and logs an alert.
- Vector delete failures propagate as errors (no log-and-return-success);
  the duplicate/leftover Mongo-style delete path in `documents/service.py`
  is removed so there is exactly one delete path.
- Tests: two tenants seeded with deliberately similar text; tenant B's
  content can never surface in tenant A's retrieval, including when
  `enterprise_id` is empty or malformed.

**FE**
- None.

**End result**
- A tenant's chatbot can only ever retrieve that tenant's documents;
  answer quality on multi-tenant collections is restored. No visible UI
  change.

**OQ**
- Stay on a shared collection with `where` filters (Option A), or move to
  collection-per-tenant (Option B)? Default to Option A unless told otherwise.

**OOS**
- Crypto-shredding / per-tenant encryption (not needed while hard delete works).

---

### TASK A2 — AI disclosure + human-escape in the chat widget - DONE

- AI Act Art. 50(1). Cheapest legal item; also delivers the §6 human-escape
  route.

**BE**
- Every entry in `GREETING_MESSAGES` and `GREETING_MESSAGES_BY_LANGUAGE`
  states the user is talking to an AI assistant, in each supported language.

**FE**
- Widget header label reads "AI Assistant" (localised), not "Support".
- A persistent, non-dismissible strip under the header for the whole
  session: "You're chatting with an AI assistant" + a "Talk to a human"
  action. Readable styling, not fine print.
- Any collapse state is keyed to `sessionStorage`, so the disclosure
  reappears for every new session.
- The AI label/icon is a clear robot/sparkle glyph plus text.
- `make build-widget` is run so `web/public/widget.js` reflects the change.

**End result**
- An end-customer opening the embedded widget immediately sees it's an AI,
  and can reach a human at any point from a visible control.

**OQ**
- Exact disclosure wording per language — pull from the Art. 50 text once
  legal provides it (placeholder acceptable until then).

**OOS**
- The `/human` chat command and backend handoff routing (Task D3).
- EU standardised AI pictogram (not finalised).

---

### TASK A3 — Harden model provider routing + mandatory encryption key - DONE

- Kills the silent US (Groq) fallback and the ephemeral-Fernet-key footgun.

**BE**
- `get_llm()` validates provider against an explicit allowlist and raises
  on anything unknown — no implicit fall-through to Groq.
- Optional `EU_SOVEREIGN_MODE` config flag that restricts the allowed
  provider/embedding set and fails loudly at startup if violated.
- `FERNET_KEY` is mandatory outside the test environment (same startup
  validation pattern as the JWT secrets); app refuses to boot without it.
- Each assistant message records which `model_provider` + `model_name`
  produced it.
- Tests cover: unknown provider rejected; missing `FERNET_KEY` blocks
  startup; model metadata persisted on messages.

**FE**
- None.

**End result**
- Customer data can never be silently routed to an unapproved/non-EU model;
  encrypted data survives restarts; every message is attributable to a model.

**OQ**
- Should Google/Groq paths be removed entirely now, or kept behind the flag?

**OOS**
- Actual migration to an EU-hosted model (Task F1).

---

## EPIC B — Phase 1: Audit log + retention foundation

### TASK B1 — Append-only audit log with tombstones - DONE

- The technical foundation every later epic depends on.

**BE**
- New `audit_log` collection + module. Records id-level events only
  (actor, action, resource_type, resource_id, enterprise_id, timestamp,
  status) — never message/document content.
- Repository exposes only insert + read; enforced at DB level via a
  dedicated Mongo user scoped to insert/find on this collection.
- Hash-chain (`prev_hash`) for tamper-evidence.
- `audit.record(...)` called at every data access/modify/delete point:
  document upload/update/delete, conversation delete, enterprise cascade
  delete (one record per collection purged, with counts), login
  success/failure.
- Every deletion writes a content-free tombstone
  (`resource_id`, `records_purged`, timestamp, actor, status).
- Read endpoint gated by RBAC (owner-level; enterprise-scoped if exposed to
  admins).
- Tests: writes are append-only in practice; tombstones contain no PII;
  hash chain verifies.

**FE**
- None (an internal audit-viewer UI is out of scope for this task).

**End result**
- Every access to and deletion of personal data leaves a queryable,
  tamper-evident record with no personal data in it.

**OQ**
- Audit-log retention window (12 vs 24 months)?

**OOS**
- Anomaly detection / alerting on the log (Epic E).
- Admin-facing audit viewer UI.

---

### TASK B2 — Automated data retention via TTL indexes - DONE

- GDPR Art. 5(1)(e). No cron job — Mongo TTL does the work.

**BE**
- Idempotent TTL index creation on startup for: `chat_messages`,
  `conversations` (TTL > messages, to avoid orphans), `notifications`,
  `auth_tokens`, and `pii_token_map` (created in Task C1).
- Retention windows are config-driven (`RETENTION_*_DAYS`), not hardcoded.
- `audit_log` explicitly has no TTL.
- A regression test asserting no request-path log record contains message
  text (locks in the currently-clean logging).
- Fix the `title generator` warning to log `type(e).__name__`, not the raw
  exception, in the request path.

**FE**
- None.

**End result**
- Conversations, messages and notifications auto-expire on a defined
  schedule; nothing is retained indefinitely.

**OQ**
- Exact retention numbers — business decision; must match the privacy
  policy. Blocking input from product/legal.

**OOS**
- Document/knowledge-base retention (customer-owned data; separate policy).

---

## EPIC C — Phase 2: PII masking

### TASK C1 — PII masking on the chat path (reversible) + encrypted vault - DONE

- The core GDPR data-minimization piece for live conversations.

**BE**
- New `pii/` module: Presidio NER + a custom regex layer (LT/LV/EE personal
  codes, IBAN, EU phone formats, email, Luhn-checked cards), with checksum
  validation where applicable.
- Masking replaces entities with deterministic, session-stable tokens
  (`{Email_1}`, same value → same token within a conversation).
- Token↔value map stored in `pii_token_map`, values encrypted at rest via
  the existing `EncryptionService`, scoped by session, with a 24h TTL
  index. Mapping never written to logs.
- Inbound user messages are masked before embeddings/LLM; the message
  content persisted to Mongo is the masked form; `notifications.preview_text`
  also stores masked text.
- Re-hydration (unmask) happens as the final step before the SSE yield —
  after citation and source-link processing.
- Tests: round-trip fidelity; per-session token independence; a known-PII
  corpus caught at 100%; vault entries expire.

**FE**
- None (masking is invisible to the end user, who still sees their real data).

**End result**
- OpenAI/embeddings never receive raw customer PII; the user still sees a
  normal, personalised reply.

**OQ — resolved**
- Which spaCy model? **Neither.** spaCy has no Lithuanian, Latvian or Estonian
  model, so NER would cost +300–500MB image and +200MB RAM to catch almost
  nothing in the primary market, and its recall could not be asserted in a test
  the way a mod-11 check can. Shipped as a deterministic, checksum-validated
  regex layer behind a `Recognizer` protocol; `PII_NER_ENABLED` is the reserved
  flag for adding Presidio later as one more recognizer.
- Container size unchanged — no new dependency, so the VPS question is moot.
- Can support staff still see customer data? **Yes**, and they do. The
  enterprise is the controller handling its own customers under
  contract/legitimate interest; GDPR asks for need-to-know access control and
  an audit trail, not blanket masking, and the AI Act adds nothing beyond the
  Art. 50 disclosure already shipped in A2. Masking guards the boundary to
  OpenAI (Ch. V / Art. 28), so storage and the provider see tokens while reads
  by an authorised viewer re-hydrate, audited as `pii.rehydrate`. Once the 24h
  vault TTL passes, transcripts stay minimised for good.

**Outside the code**
- Confirm the OpenAI DPA and zero-retention setting on the account. That is
  what carries the legal weight of the transfer; masking is the minimisation
  measure on top of it.

**OOS**
- Document-ingestion masking (Task C2).

---

### TASK C2 — PII redaction at document ingestion - DONE

- Same masking layer, applied to uploaded knowledge-base content.

**BE**
- Uploaded document text is passed through the masking layer *before*
  chunking/vectorization.
- Documents use irreversible redaction (no vault entry, no re-hydration) —
  distinct from the reversible chat path — to avoid an unbounded vault.
- Decision implemented for the raw `file_data` base64 copy: dropped, or
  encrypted at rest (see OQ).
- Tests: no raw PII reaches chunks or the vector store for a PII-laden
  sample document.

**FE**
- If originals are no longer stored, the admin document-preview UI degrades
  gracefully (shows redacted text instead of erroring).

**End result**
- Knowledge-base vectors and stored text contain no personal data; embeddings
  are computed on redacted content.

**OQ — resolved**
- Keep the original, encrypted. An uploaded document is the customer's own
  record and EuroBot is a processor, so destroying it unilaterally is not ours
  to do; Art. 32 is met by encrypting `file_data` at rest and gating the view
  endpoint by role. What must never reach a third-party model is the derived
  content, and that is redacted irreversibly: `text_content`,
  `document_chunks`, and the vectors.

**OOS**
- Reversible tokenization for documents (intentionally not done).

---

## EPIC D — Phase 3: User rights & consent

### TASK D1 — Widget consent gate + storage hygiene - DONE

- GDPR consent capture for anonymous widget users; firm up the cookieless
  claim.

**BE**
- Consent is recorded server-side before processing that relies on it
  (`consent_given_at`, `policy_version`, `enterprise_id`, `session_id`);
  reuses the existing `privacy_policy_version` config.
- A consent-withdrawal endpoint that actually stops the relevant
  processing (not a no-op toggle) and writes an audit record.

**FE**
- Before the first message is sent (not on widget load), the widget shows a
  short consent notice with a privacy-policy link and a "Start chat" action;
  conversation creation moves to after consent.
- Widget conversation ID moves from `localStorage` to `sessionStorage` (or
  gains an explicit expiry matching the retention window).
- `make build-widget` run.

**End result**
- Anonymous users give informed consent before their chat is processed, can
  withdraw it, and are no longer silently re-linked to old conversations
  across sessions.

**OQ — resolved**
- Legal basis for core chat: **legitimate interest / contract, not consent.**
  Answering a support question the user themselves opened is covered by
  Art. 6(1)(b)/(f), and the EDPB disfavours consent where another basis
  genuinely applies — consent must be freely withdrawable, and withdrawing it
  here would have to break the service the user asked for. What is mandatory
  is Art. 13 transparency, so the widget shows a **notice with a
  privacy-policy link, not a gate**, and conversation creation was left where
  it was. AI Act Art. 50(1) requires disclosure only (shipped in A2) and adds
  no consent requirement. Confirm with legal before launch; the code change to
  make the notice blocking is small if they disagree.
- Consent is captured server-side for the thing that does need it:
  cross-session history persistence (`ConsentType.CHAT_HISTORY_PERSISTENCE`),
  which the "Remember chats" opt-in already gated client-side but left with no
  server record of when or under which policy version.
- Withdrawal is not a flag: it calls `revoke_all_for_user`, so every resume
  credential stops working server-side even if the browser never sends its
  token back.

**Deviation from the FE bullet above**
- There is no widget conversation ID in `localStorage` and has not been for
  some time. What persists is the anonymous JWT plus an *opt-in* resume token,
  so the "silently re-linked" premise was already stale. Moving the JWT to
  `sessionStorage` outright would have capped Art. 15/17 erasure at a single
  tab and broken the shipped opt-in. Implemented instead as **`sessionStorage`
  by default, promoted to `localStorage` only on "Remember chats"** — see
  `web/src/widget/widgetTokenStorage.ts`. Every token reader goes through
  `readAuthToken()` in `web/src/api/client.ts`; a call site that reads
  `localStorage` directly will silently create a second anonymous user.

**OOS**
- Deletion/export flows (Tasks D2, D3).

---

### TASK D2 — Data export & right-to-erasure endpoints - DONE

- GDPR Art. 15/17/20. Cascades across every store.

**BE**
- `GET /users/me/export` returns machine-readable JSON pulling from
  conversations, chat_messages, user profile, consent records, notifications.
- `DELETE /users/me/data` purges across all stores: chat_messages,
  conversations, notifications, vector store (conversation-knowledge),
  `conversation_knowledge`, `pii_token_map`, auth_tokens — then writes a
  tombstone to `audit_log`.
- Vector-store deletion in this path fails loudly; a partial erasure never
  reports success.
- Reuses the enterprise cascade-delete pattern, scoped to one user/session.
- Tests: export contains data from every store; deletion leaves nothing in
  any store except the audit tombstone; partial failure surfaces as an error.

**FE**
- None required here (surfaced via chat commands in Task D3), but export
  download link must be returnable to a caller.

**End result**
- A user's data can be fully exported as JSON and fully erased with a
  verifiable audit trail.

**OQ — resolved**
- Identifier for anonymous sessions: **the `user_id` in the presented JWT.**
  That is the strongest identification available and requires collecting
  nothing new, which is what Art. 11 contemplates — a controller is not
  obliged to acquire extra identifying data to service a rights request, and
  doing so would build the very profile the widget exists to avoid.

**Decisions that departed from the bullets above**
- **Export is returned inline as JSON**, not as a download link. A stored
  export is a second copy of the person's whole file needing its own
  encryption, retention and access control; returning it under the caller's
  existing token creates no new artifact. The widget turns it into a file
  client-side.
- **Erasure is two calls.** `POST /users/me/data/erasure-token` issues a
  short-lived single-use token that `DELETE /users/me/data` requires. These
  endpoints are reachable with an anonymous widget token held in browser
  storage, and one captured token should not be enough to irreversibly destroy
  someone's data.
- **`conversation_knowledge` is deliberately NOT purged.** Summaries are
  generated from the stored transcript, which Task C1 stores masked, so they
  contain placeholder tokens rather than personal data. This is asserted by
  `api/tests/conversation_knowledge/test_no_raw_pii.py` — **if that test ever
  fails, this decision must be revisited and the cascade extended.**
- **No vector-store deletion in this path**, and none is needed: everything
  indexed is enterprise-owned (documents redacted irreversibly by C2, plus the
  masked-derived knowledge summaries). There is no per-user vector, so there
  is no partial-erasure risk to guard against.

**OOS**
- The chat-command UX that triggers these (Task D3).

---

### TASK D3 — In-chat rights commands + human handoff - DONE

- Makes D2 and the human-escape route reachable regardless of phrasing.

**BE**
- Command router intercepting before the RAG call:
  `/deletemydata` (confirm → purge via D2), `/mydata` (export link via D2),
  `/human` (immediate handoff, no LLM call).
- Existing English live-support regexes extended with Lithuanian
  equivalents.
- Each command writes an audit record.

**FE**
- Persistent widget-header button(s) for "Talk to a human" (shared with A2's
  strip) and access to data rights, so the feature doesn't depend on the
  user typing the right phrase.
- Confirmation UI for destructive `/deletemydata`.
- `make build-widget` run.

**End result**
- Any user — including Lithuanian speakers — can reach a human, export their
  data, or delete it, from visible controls or simple commands.

**Implementation notes**
- Commands are intercepted **before `pii.mask` and before persistence** in
  `stream_assistant_response`. The ordering is load-bearing: a command is an
  instruction, not conversation content, so masking one would mint vault
  entries for nothing and persisting one would drop `/deletemydata` into the
  transcript the user is about to export.
- Matching is **whole-message only**, so "how do I use /deletemydata?" reaches
  the assistant instead of opening a deletion offer.
- `/mydata` and `/deletemydata` emit a *directive* rather than carrying data.
  The client acts on it by calling the `/users/me` endpoints, which keeps
  authorization, the work and the audit record in one place.
- The data directives use `response_type: neutral`. The client treats
  `not_answered` as a handoff proposal regardless of `answer_type`, so reusing
  it would pop the "talk to a person?" modal on `/mydata`.
- Much of the FE ask was already shipped by A2 — the persistent "Talk to a
  human" control and the confirm-dialog pattern. What was added is the data
  rights row and an erasure confirmation reusing that dialog.

**OQ**
- None.

**OOS**
- The underlying export/delete logic (Task D2).

---

## EPIC E — Phase 4: Breach detection

### TASK E1 — Anomaly detection + alerting + incident records

- GDPR Art. 33/34. Depends on Epic B.

**BE**
- Detection hook in the audit-write path (in-process, counter-based, no new
  infra) for: bulk reads, repeated exports, failed-auth spikes,
  cross-tenant access attempts, off-hours admin access.
- Alerts fire to a monitored human channel — Slack/Discord webhook or the
  existing SMTP sender. "Written to a log file" does not satisfy this.
- `security_incidents` collection with `detected_at` (awareness time — starts
  the 72h clock) kept distinct from `event_window_start`/`event_window_end`.
- Scope-query helpers over `audit_log`: given actor + time window, return
  distinct affected `resource_id`s and distinct affected users, in seconds.
- Tests: each signal triggers an incident + alert; scope queries return
  correct counts fast.

**FE**
- None.

**End result**
- Suspicious access generates a real-time alert to a human and a timestamped
  incident record, with affected-scope numbers queryable for the 72h
  notification.

**OQ**
- Alert channel choice (Slack/Discord vs email)? Who is on-call?
- Concrete thresholds per signal — tune to real traffic.

**OOS**
- ML-based anomaly detection (thresholds are sufficient).
- The legal notification template itself (non-code).

---

## EPIC F — Phase 5: Ongoing hardening

### TASK F1 — EU-hosted inference migration

- Data-sovereignty for the "EuroBot" claim; typically cheaper than current.

**BE**
- LLM and embedding calls route to an EU-hosted provider (OpenAI EU
  residency, Mistral, or Scaleway — decision in OQ).
- Embeddings moved off US `text-embedding-3-small` to the chosen EU option
  (or self-hosted `bge-m3`).
- Works behind the `EU_SOVEREIGN_MODE` flag from Task A3.
- Existing conversations/vectors remain queryable (or a re-embedding
  migration is provided if the embedding model changes).
- Tests/smoke: end-to-end chat + ingestion against the new provider.

**FE**
- None.

**End result**
- Customer data is processed only by EU-hosted models; the sovereignty claim
  is technically true.

**OQ**
- Provider choice: OpenAI EU (no code change, €0) vs Mistral (cheaper,
  strongest sovereignty) vs Scaleway (OpenAI-compatible)? **Business
  decision.**
- If the embedding model changes, is a re-embed of existing documents in
  scope?

**OOS**
- Self-hosted GPU inference (only if watermarking becomes mandatory).

---

### TASK F2 — Object-level authorization audit + network isolation

- Closes the "role check ≠ ownership check" gap and exposes DB ports.

**BE**
- Every endpoint taking a resource ID verifies the resource's
  `enterprise_id` matches the caller's token, via a shared
  `verify_enterprise_access` dependency — not just a role check.
- Per-endpoint test asserting 403 when tenant A requests tenant B's resource.
- Production deploy/compose does not publish Mongo/Chroma ports (internal
  Docker network or Hetzner private network); Mongo auth enabled.

**FE**
- None.

**End result**
- A tenant cannot access another tenant's records by guessing IDs; databases
  are unreachable from the public internet.

**OQ**
- Target production network model — Docker-internal, Hetzner private net, or
  managed Atlas?

**OOS**
- The vector-retrieval tenant filter (already done in Task A1).

---

### TASK F3 — AI output marking + watermark-detection stub

- Art. 50(2), applies from **2 Dec 2026**. Metadata marking, not statistical
  watermarking.

**BE**
- Assistant messages carry an `ai_generated: true` marker; exported
  transcripts include an equivalent machine-readable marker.
- A documented, non-functional stub endpoint for watermark-detection
  interoperability (pending the Feb 2027 CEN-CENELEC spec).

**FE**
- Exported/downloaded transcripts visibly indicate AI-generated content.

**End result**
- AI-generated content is machine-markable today, with a placeholder ready
  for the finalised interoperability standard.

**OQ**
- None — statistical watermarking is explicitly deferred (requires
  self-hosted logit access).

**OOS**
- Token-sampling watermarking; building against the unfinalised
  interoperability spec.

---

## Non-code (route to legal/compliance — track separately)

Not agent tasks. Listed so nothing is lost; several are blocked on the code
above.

- **DPIA** (Art. 35) — fed by Epics A–C findings.
- **ROPA** (Art. 30) — needs retention numbers (B2) + provider list (A3/F1).
- **DPAs / SCCs** with every processor (OpenAI, Google, Groq, Supabase,
  Hostinger, Cloudflare, host) — shrink the list via A3/F1 first.
- **Privacy policy rewrite** — must match B2 retention + F1 provider + D2/D3
  rights.
- **Art. 33 breach-notification template** — depends on E1 scope queries.
- **Consent-records retention policy** — pairs with D1.
- **Account settings:** OpenAI EU residency + zero-retention; Supabase EU
  region; set `FERNET_KEY` everywhere.
- **Org:** name the person who owns the 72h clock and receives E1 alerts;
  decide retention numbers (B2) and chat legal basis (D1).

---

## Known gaps found while implementing, not yet tasks

- **`cascade_delete` never purges `conversation_knowledge` or its vectors.**
  `api/app/api/admin/enterprise_admin_service.py` deletes documents, chunks,
  conversations, messages, users, settings and the PII vault, but knowledge
  summaries and their Chroma entries survive the deletion of the enterprise
  they belong to. Not a personal-data leak — the summaries are derived from
  masked transcripts (see D2) — but it does leave orphaned tenant content and
  orphaned vectors in a shared collection. Worth its own ticket.
