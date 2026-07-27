# EU AI Act + GDPR Compliance Plan — EuroBot

**Audited against commit `d1f64e2` (branch `main`), 2026-07-18.**

This document takes the legal requirement list and translates it into
developer language: what each rule actually means, what the codebase does
today, and a concrete (cheap) route to implement it.

**Status key**

| Symbol | Meaning |
| --- | --- |
| 🔴 **Absent** | Nothing in the codebase addresses this |
| 🟡 **Partial** | Something exists but does not fully satisfy the rule |
| 🟢 **Present** | Satisfied as-is (may still need a doc/test) |

**Cost key** — every recommendation below prefers free/open-source. `€0`
means no new vendor spend; anything with a price is flagged explicitly.

---

## Executive summary — what to fix first

| # | Issue | Why it's first | Effort |
| --- | --- | --- | --- |
| 1 | **Tenant filter on vector search is applied in Python *after* the search** (`rag_chain.py:185-193`) | This is a live cross-tenant data-leak risk, not just a compliance gap. Also silently degrades answer quality. | ~1 day |
| 2 | **No "you are talking to an AI" disclosure in the widget** | AI Act Art. 50(1) is already in force. Cheapest fix on the list. | ~2 hours |
| 3 | **No PII masking anywhere** | Raw customer messages and uploaded documents go straight to OpenAI. Core GDPR Art. 5(1)(c) failure. | ~1 week |
| 4 | **No retention limits** | Conversations, messages and documents are kept forever. GDPR Art. 5(1)(e). Fixable with Mongo TTL indexes — no cron job needed. | ~1 day |
| 5 | **No audit log, no breach detection** | Art. 30/33 have no technical foundation today. | ~1 week |
| 6 | **No user-rights endpoints** (delete-my-data, export) | Art. 15/17 requests currently need manual DB surgery. | ~3 days |

---

# PART 1 — Code changes needed

---

## 1. PII Masking Proxy (data minimization, GDPR Art. 5(1)(c))

### What the rule actually means

Before any personal data leaves your system — to OpenAI, to the embedding
API, or into the vector database — strip out names, emails, phone numbers,
IBANs, personal codes, and so on. Replace them with placeholder tokens.
When the AI's answer comes back, swap the placeholders for the real values
again, so the user still sees a normal, personalised reply.

Think of it as a two-way translator sitting between your users and OpenAI.
OpenAI never sees "Jonas Urnezius, jonukasu@gmail.com" — it sees
`{Name_1}, {Email_1}`.

### Current state: 🔴 Absent (all 8 sub-items)

| Sub-requirement | Status | Evidence |
| --- | --- | --- |
| NER masking on inbound messages | 🔴 Absent | `chat_message_service.py:352` passes `query=user_message` raw into `RAGChain.astream()`, which sends it to both the embedding API and the LLM |
| Masking at document ingestion | 🔴 Absent | `documents/service.py:71-72` → `_extract_text()` → `_chunk_text()` → `_index_chunks_in_vector_store()`, no filtering step; raw text is also stored in Mongo (`text_content`) and the whole original file is base64'd into `file_data` |
| Deterministic reversible tokens | 🔴 Absent | No masking exists at all |
| Regex fallback layer | 🔴 Absent | — |
| Encrypted token↔value mapping | 🔴 Absent | — |
| Per-session TTL on the mapping | 🔴 Absent | — |
| Mapping never written to logs | 🟢 N/A (nothing to leak yet) | Logging is clean today — see §3 |
| Re-hydration only at presentation layer | 🔴 Absent | — |

**Extra finding not in the checklist:** `notifications` records store
`preview_text=user_message[:120]` (`chat_message_service.py:225`) — raw
customer text copied into a second collection. Any masking work must cover
this path too, and any deletion routine must purge it.

### Implementation route

**Library: Microsoft Presidio** — MIT licence, free, runs locally, has EU
language support. Add to `api/requirements.txt`:

```
presidio-analyzer>=2.2
presidio-anonymizer>=2.2
spacy>=3.7
# plus a model, downloaded in the Dockerfile:
#   python -m spacy download xx_ent_wiki_sm   (multilingual, ~11MB)
#   or lt_core_news_sm / en_core_web_sm for better per-language accuracy
```

Note this adds ~300–500MB to the container image and ~200MB RAM. On a small
VPS that matters — budget for it. Presidio also adds 20–80ms per message,
which is negligible next to the LLM call.

**New module: `api/app/api/infrastructure/pii/`**

```
pii/
  recognizers.py   # custom regex recognizers (see below)
  masker.py        # PIIMasker: mask(text, session_id) -> (masked, mapping)
  vault.py         # PIITokenVault: encrypted Mongo-backed token store
```

**Step 1 — the masker.** One class with two methods:

- `mask(text, session_id) -> masked_text` — runs Presidio, then the regex
  layer, replaces each hit with `{Type_N}` where `N` is stable *within a
  session* (same email seen twice → same token both times). Writes each
  token→value pair to the vault.
- `unmask(text, session_id) -> text` — simple token substitution using the
  vault.

Determinism matters: use an ordered dict keyed on the raw value, so
`{Email_1}` always maps back to the same address inside one conversation.

**Step 2 — the regex fallback.** Presidio's NER will miss local formats.
Register custom `PatternRecognizer`s for at minimum:

| Type | Pattern notes |
| --- | --- |
| Lithuanian personal code | 11 digits, first digit 3–6, with checksum validation |
| Latvian / Estonian personal codes | similar national formats |
| IBAN | `[A-Z]{2}\d{2}[A-Z0-9]{11,30}` + mod-97 check |
| EU phone numbers | `+370…`, `+371…`, `8-6xx…` local forms |
| Email | belt-and-braces over the NER hit |
| Payment cards | Luhn-validated |

Validate checksums where possible — it cuts false positives sharply, and a
false positive here silently corrupts the user's question.

**Step 3 — the vault (encrypted, TTL'd).** You already have
`EncryptionService` (`infrastructure/security.py`) with a Fernet key. Reuse
it — no new dependency:

```
Mongo collection: pii_token_map
  { session_id, token, value_encrypted, created_at }
  index: { session_id: 1, token: 1 }
  index: { created_at: 1 }  with expireAfterSeconds = 86400   # 24h TTL
```

`value_encrypted = encryption.encrypt_at_rest(raw_value)`. Mongo's TTL
monitor purges expired rows automatically every 60s — that *is* the
"scheduled job", no cron needed. Cost: €0.

⚠️ **Blocker to fix first:** `EncryptionService.__init__`
(`security.py:14`) falls back to `Fernet.generate_key()` when `FERNET_KEY`
is unset. That means a restart silently makes every previously-encrypted
value undecryptable. Make the key mandatory outside tests, the same way
`config.py:152-169` already does for the JWT secrets.

**Step 4 — wire it into the request path.** In
`chat_message_service.stream_assistant_response()`:

```
masked_query  = masker.mask(user_message, conversation_id)
# ... everything downstream (embeddings, retrieval, LLM) uses masked_query
# store the MASKED text in Mongo as the message content
# ...
final_text = masker.unmask(full_response, conversation_id)   # LAST step,
                                                             # just before yield
```

The re-hydration must be the final transformation before the SSE yield —
after `_append_source_citations`, after `_strip_source_links`. Anything
that persists or logs must see the masked form.

**Step 5 — ingestion.** In `documents/service.py:71`, mask `text_content`
before `_chunk_text()`. Design decision to make here: document PII usually
should *not* be re-hydratable — a knowledge-base file has no "session".
Cheapest correct approach is **irreversible redaction for documents**
(replace with `{Name}`, no vault entry) and **reversible tokenisation for
chat messages only**. This also avoids an unbounded, never-expiring vault.

Also decide whether to keep storing the original file in `file_data` as
base64 — that's an unmasked copy of every uploaded document sitting in
Mongo. If the customer needs the original for preview, encrypt it at rest;
if not, drop it.

**Step 6 — tests.** Add `api/tests/infrastructure/test_pii_masker.py`
asserting: same value → same token within a session; different sessions →
independent numbering; round-trip `unmask(mask(x)) == x`; and a
known-PII corpus that must be 100% caught.

---

## 2. Vector Database

### What the rule actually means

Two things. (a) When you delete something, it must really be gone from the
vector index — not just hidden behind a flag. (b) When customer A asks a
question, the similarity search must only ever *look at* customer A's
vectors. Filtering out customer B's results after the search has already
returned them is not good enough.

### Current state

| Sub-requirement | Status | Evidence |
| --- | --- | --- |
| Hard deletes, not soft deletes | 🟢 Present | `documents/service.py:481-511` and `vector_store.py:31-41` call Chroma's `delete(where=...)`; Mongo side uses real `delete_many` (`chunk_repository.py:20`, `enterprise_admin_service.py:116-171`). No `is_deleted` flags anywhere in the codebase. |
| Crypto-shredding fallback | 🔴 Absent — but **not needed**, since hard delete works. Document this as a deliberate decision. |
| Tenant filter as **pre**-filter | 🔴 **Absent — this is the critical finding** | `rag_chain.py:180-193` |
| No cross-tenant leakage under malformed filter | 🔴 Absent | Filter is client-side only |

### 🔴 The critical bug

```python
# rag_chain.py:180-193  — current behaviour
docs = await asyncio.to_thread(self.retriever.invoke, query)   # searches ALL tenants

if enterprise_id:                                              # then filters in Python
    docs = [d for d in docs if d.metadata.get("enterprise_id") == enterprise_id
                            or d.metadata.get("org_id") == enterprise_id]
```

Three separate problems:

1. **Leak risk.** If `enterprise_id` is ever `None` — and the signature
   defaults it to `None` — the filter is skipped entirely and every
   tenant's chunks are eligible for the answer. The safety of the whole
   multi-tenant boundary rests on one Python `if`.
2. **Silent quality loss.** `k=4` (`RETRIEVER_TOP_K`) is applied *before*
   filtering. With ten tenants in one collection, the four nearest chunks
   are probably other tenants' documents — they get discarded and the
   answer is built from nothing. The bot looks broken and nobody knows why.
3. Even when it works, snippets from other tenants have already been loaded
   into this process's memory.

### Implementation route

**Option A (recommended, ~1 day, €0): server-side `where` filter.**
Chroma applies metadata filters inside the index, before scoring.

```python
# vector_store.py — accept a filter
def as_retriever(self, enterprise_id: str, internal_use_only: bool = False):
    where = {"$and": [
        {"enterprise_id": {"$eq": enterprise_id}},
        {"internal_use_only": {"$eq": internal_use_only}},
    ]}
    return self._store.as_retriever(search_kwargs={"k": k, "filter": where})
```

Then make `enterprise_id` a **required** parameter in `RAGChain.astream()`
and `RAGChain.__init__` — no `| None`, no default. If it's missing, raise,
don't fall through. Build the retriever per-request rather than once in
`__init__` (the chain is already constructed per-message at
`chat_message_service.py:328`, so this costs nothing).

Keep the Python filter as a **defence-in-depth assertion**: if any returned
doc has a mismatched `enterprise_id`, log an alert and drop the whole
result set. That turns a silent leak into a loud one.

**Option B (stronger isolation, ~2 days, €0): collection per tenant.**
`chroma_collection = f"tenant_{enterprise_id}"`. Cross-tenant retrieval
becomes structurally impossible rather than filter-dependent, and tenant
deletion becomes a single `delete_collection()` call. Downside: Chroma
degrades past a few hundred collections, and you need a migration for
existing data.

**Recommendation:** do Option A now (it's a small diff and closes the
leak), and revisit Option B if you ever move to a per-tenant-encryption
model. Crypto-shredding is unnecessary overhead while hard delete works.

**Also fix:** `vector_store.py:31-41` swallows every delete exception via
`logger.exception` and returns success. A failed vector deletion is a
failed Art. 17 erasure — it must propagate. `documents/service.py:481-511`
also probes for a `_collection.delete_many` attribute that Chroma doesn't
have (it looks like leftover MongoDB-vector code) and falls through to
`delete_document`. Clean this up so there is exactly one delete path.

**Tests:** add a test that seeds two tenants' chunks with deliberately
similar text and asserts tenant B's content can never appear in tenant A's
retrieval — including when `enterprise_id` is empty or malformed.

---

## 3. Logging & Audit Trail

### What the rule actually means

Ordinary application logs (errors, timings, token counts) must never
contain what people typed. Separately, you need a *second*, tamper-evident
log that records who touched which personal data and when — that's the
record you hand a regulator. And conversation data must not sit around
forever; it needs an automatic expiry.

### Current state

| Sub-requirement | Status | Evidence |
| --- | --- | --- |
| App logs free of message content | 🟢 **Present** | All 18 `logger.*` calls audited. They log exception objects, `conversation_id`, `enterprise_id` — never `content` or `user_message`. Good discipline; add a test so it stays that way. |
| Separate append-only audit log | 🔴 Absent | No audit collection, module, or writes anywhere |
| Audit log encrypted + RBAC | 🔴 Absent | — |
| Content-free deletion tombstones | 🔴 Absent | `documents/service.py:205` and `conversation_service.py:158` delete silently, leaving no record |
| Automated session/context expiry | 🔴 Absent | **No TTL index exists on any collection.** No `create_index` call anywhere in `api/app`. Conversations, messages, notifications and documents are retained indefinitely. |

⚠️ **Watch item:** `logger.warning("Failed to generate conversation title: %s", e)`
(`chat_message_service.py:931`) — if the LLM SDK ever puts the prompt into
its exception message, user text lands in the logs. Log `type(e).__name__`
instead of `e` in the request path.

### Implementation route

**A. Audit log — new module `api/app/api/audit/`, €0**

```
Mongo collection: audit_log
  { _id, ts_utc, actor_id, actor_role, actor_ip_hash,
    action,          # read | export | delete | consent_grant | consent_withdraw | login
    resource_type,   # conversation | document | user | vector
    resource_id,     # ID ONLY — never content
    enterprise_id, request_id, status }
```

Rules that make it "append-only": the repository class exposes only
`insert()` and `find()` — no update, no delete methods, ever. Then enforce
it at the database level with a dedicated Mongo user that has
`insert` + `find` privileges on this collection and nothing else, used by
its own connection. Application-level discipline alone is not "append-only".

For tamper-evidence on a budget: store a `prev_hash` on each record
(SHA-256 of the previous entry) to form a hash chain. A regulator can then
verify nothing was excised. Free; ~20 lines.

Encryption: the fields are IDs and enum values, not content, so
field-level encryption is overkill. Rely on encryption-at-rest at the
volume/disk level, and put an RBAC gate on the read endpoint —
`Depends(require_owner)` at minimum. Don't expose an audit-read endpoint to
enterprise admins without scoping it to their own `enterprise_id`.

**B. Wire it in.** Call `audit.record(...)` at every one of these points —
this list is the technical dependency for the Art. 33 template in §7:

- `documents/service.py` — `upload`, `update`, `delete`
- `conversation_service.py` — `delete`
- `admin/enterprise_admin_service.py` — cascade delete (one record per
  collection purged, with counts)
- `auth/service.py` — login success/failure
- new user-rights endpoints (§6) — export, delete-my-data, consent changes

**C. Tombstones.** Every deletion writes:
`{action: "delete", resource_type, resource_id, ts_utc, actor_id, status: "ok", records_purged: N}`.
No filename, no text, no email — the ID is enough to prove the erasure
happened without recreating the data you just erased.

**D. Retention — Mongo TTL indexes, €0, no cron.**

Add a startup hook in `main.py` (`@app.on_event("startup")` or the lifespan
handler) that calls `create_index` idempotently:

| Collection | Field | TTL | Rationale |
| --- | --- | --- | --- |
| `chat_messages` | `created_at` | 90 days | conversation content |
| `conversations` | `updated_at` | 90 days | must exceed message TTL |
| `notifications` | `created_at` | 30 days | contains `preview_text` |
| `pii_token_map` | `created_at` | 24 hours | see §1 |
| `auth_tokens` | `expires_at` | 0 (expire at timestamp) | |
| `audit_log` | — | **no TTL** | keep 12–24 months; deliberate |

Pick the actual numbers with whoever owns the product, then write them into
the privacy policy — the policy and the index must agree, and the number in
the policy is the one you'll be held to. Make them configurable via
`config.py` (`RETENTION_MESSAGES_DAYS` etc.) so different customers can be
tuned without a code change.

Note the ordering trap: if `conversations` expires before `chat_messages`,
you get orphaned messages that no deletion routine will ever find.

**E. Regression test.** A test that walks the request path with a
capturing log handler and asserts no log record contains the message text.
Cheap insurance against someone adding a debug line later.

---

## 4. Model / Inference Layer

### What the rule actually means

Know exactly which AI provider you're sending data to, and make sure a
retry or fallback can't quietly send it somewhere else — especially outside
the EU. Watermarking (marking AI text so it can be detected later) needs
control over how the model picks words, which a third-party API doesn't
give you.

### Current state

| Sub-requirement | Status | Evidence |
| --- | --- | --- |
| Which backend(s)? | 🟢 Identified | `langchain/llm.py` supports **three**: OpenAI (`ChatOpenAI`), Google Gemini (`ChatGoogleGenerativeAI`), **Groq (`ChatGroq`) — and Groq is the fallback when `provider` is anything unrecognised**. Default from `config.py:46-47` is `openai` / `gpt-5.4-nano-2026-03-17`. Embeddings: OpenAI `text-embedding-3-small` (`config.py:55-56`). Per-enterprise BYOK OpenAI keys are supported (`enterprise_settings`). |
| No silent non-EU fallback | 🔴 **Absent** | `llm.py:50-59` — any unknown provider string falls through to Groq (US). Nothing pins a region on the OpenAI or Gemini paths either. |
| Azure zero-retention | 🟢 N/A | Azure OpenAI is not used |
| Watermarking feasible? | 🔴 **Blocking architectural gap** | All three backends are HTTP APIs with no logit access. Cannot be added as config. |
| Art. 50(2) deadline | 🟢 Noted | **2 Dec 2026** for systems on the market before 2 Aug 2026. Sequence after §5. |

### Implementation route

**A. Kill the silent fallback (~1 hour, €0).** In `llm.py`, replace the
`# groq (default)` fall-through with an explicit whitelist:

```python
ALLOWED_PROVIDERS = {"openai", "gemini", "groq"}
if provider not in ALLOWED_PROVIDERS:
    raise ValueError(f"Unsupported MODEL_PROVIDER: {provider}")
```

If you make a data-sovereignty claim to customers, go further: gate the
allowed set on an `EU_SOVEREIGN_MODE` config flag, so a misconfigured env
var fails loudly at startup instead of quietly routing customer data to a
US endpoint.

**B. EU-hosted inference options, cheapest first.**

| Option | Where | Cost | Notes |
| --- | --- | --- | --- |
| **OpenAI EU data residency** | EU | €0 extra | Available on paid API tiers. Set the regional endpoint + zero-retention on the account. Cheapest path — no code change beyond the base URL. |
| **Mistral La Plateforme** | Paris | ~50–70% cheaper than GPT-class | LangChain has `langchain-mistralai`; near drop-in for `ChatOpenAI`. Strongest sovereignty story for an "EuroBot". |
| **Scaleway Generative APIs** | Paris/Amsterdam | pay-per-token, cheap | OpenAI-compatible — works with existing `ChatOpenAI` by changing `base_url`. |
| **Self-hosted Mistral 7B / Llama** on Hetzner GPU | Falkenstein/Helsinki | ~€200+/mo | Only justified if watermarking becomes mandatory for you (see D). |

Embeddings need the same treatment — `text-embedding-3-small` is a separate
US call today. Mistral Embed or a self-hosted `bge-m3` (free, runs on CPU)
are the EU alternatives.

**C. Record which model answered.** Store `model_provider` + `model_name`
on each assistant message. Without it you cannot answer "which model
processed this person's data?" after a provider switch — a question both
Art. 30 and any breach investigation will ask.

**D. Watermarking — flag, don't build.** Report this to your compliance
lead as a **blocking architectural gap**: with OpenAI/Gemini/Groq you
cannot implement token-sampling watermarks. Your options are (i) migrate to
self-hosted open weights, or (ii) satisfy Art. 50(2) through
machine-readable *metadata* marking rather than statistical watermarking —
which is what most SaaS chatbots will do.

The cheap, defensible move now: mark AI output in metadata (an
`ai_generated: true` flag on assistant messages, and an equivalent marker
in any exported transcript), ship the §5 disclosure banner, and leave the
watermark-detection interoperability endpoint as a documented stub. The
CEN-CENELEC interoperability standard due Feb 2027 is not finalised —
building against it now would be wasted work.

---

## 5. User-Facing Disclosure (AI Act Art. 50(1)/(4))

### What the rule actually means

A person must be able to tell, immediately and without hunting, that
they're talking to a machine. A line in the terms of service does not
count.

### Current state: 🔴 Absent in the widget

| Sub-requirement | Status | Evidence |
| --- | --- | --- |
| Persistent visible disclosure at session start | 🔴 Absent | `widget/WidgetShell.tsx:112-117` — the header literally reads **"Support"**. The greeting messages (`langchain/config.py:98-117`) are "Hello! How can I help you today?" — no AI mention in either language. |
| Not dismissible-forever | 🔴 Absent | — |
| Matches EU visual "AI" icon standard | 🔴 Absent | The toggle button is a generic speech bubble (`WidgetShell.tsx:227-240`) |

The only AI mention anywhere is `components/chat/EmptyChat.tsx:31`
("our AI assistant") — inside the authenticated `/chat` app, on an empty
state that disappears as soon as the conversation starts. It does not cover
the embedded widget, which is the surface end-customers actually meet.

### Implementation route — cheapest item on this list, ~2 hours, €0

**1. Header label.** `WidgetShell.tsx:112-117`, change `Support` to
`AI Assistant` (localised: `AI asistentas`). One line.

**2. Persistent sub-header strip.** Add a non-dismissible bar directly
under the widget header, visible for the whole session:

> 🤖 You're chatting with an AI assistant. [Talk to a human]

Styling matters here — it must be readable, not grey-on-grey fine print.
Include the human-handoff link in the same strip and you close §6's escape
route requirement at the same time.

**3. Greeting text.** Add the disclosure to every entry in
`GREETING_MESSAGES` and `GREETING_MESSAGES_BY_LANGUAGE`
(`langchain/config.py:98-117`), so it's also present in the transcript, not
just the chrome. E.g. *"Hi! I'm an AI assistant — how can I help?"* /
*"Sveiki! Esu dirbtinio intelekto asistentas — kuo galiu padėti?"*

**4. Dismissibility.** If you add a collapse control, key it to
`sessionStorage`, never `localStorage` — it must return for every new
session.

**5. Icon.** No mandatory EU "AI" pictogram is finalised. Use a clear robot
/ sparkle glyph plus the text label; text is what carries the legal weight.
Revisit if a harmonised standard lands.

**⚠️ Rebuild step:** `web/public/widget.js` is a committed build artifact.
Editing `web/src/widget/` does **not** update it — run `make build-widget`
or the change never reaches a single customer site.

---

## 6. User Rights / Consent Flows

### What the rule actually means

People must be able to say yes before you process their data, change their
mind later, get a copy of what you hold, ask for it to be deleted, and
reach a human being.

### Current state

| Sub-requirement | Status | Evidence |
| --- | --- | --- |
| Consent capture gating processing | 🟡 **Partial** | Registration has a `privacy_accepted` checkbox (`auth/RegisterForm.tsx:258`, `CustomerRegisterForm.tsx:101`), and the landing page has a marketing opt-in (`WaitlistForm.tsx:80`). **But anonymous widget users get no consent step at all** — `WidgetAuthContext.tsx:43` mints an anonymous token and `WidgetShell.tsx:32` opens a conversation before the user has seen anything. |
| Withdraw-consent path | 🔴 Absent | No endpoint, no UI |
| `/deletemydata` command | 🔴 Absent | No chat-command handling exists. `chat_message_service.py:506` parses only live-agent phrases. |
| Data export | 🔴 Absent | No export endpoint anywhere |
| "Talk to a human" always reachable | 🟡 **Partial** | `_is_live_support_request()` (`chat_message_service.py:506-518`) matches 8 English regexes. **No button**, and no Lithuanian patterns — despite the product shipping Lithuanian throughout. A Lithuanian user cannot reach a human. |
| Cookieless | 🟡 **Partial** | No cookies are set (verified — no `document.cookie` anywhere). But `localStorage` is used for a persistent widget token (`WidgetAuthContext.tsx:7,44`) and a persistent conversation ID (`WidgetShell.tsx:6,34`). The JWT expires in 60 min (`jwt_anonymous_expiration_minutes`) but **the conversation ID never expires** — it re-links a returning visitor to their old conversation indefinitely. That is persistent tracking by a different mechanism; don't claim "cookieless, no tracking" without qualifying it. |

### Implementation route

**A. Widget consent gate (~1 day, €0).** Before the first message is sent
(not on widget load — opening a chat window isn't consent), show a short
notice with the privacy-policy link and a "Start chat" button. Record
`{consent_given_at, policy_version, enterprise_id, session_id}` server-side —
`config.py:96` already tracks `privacy_policy_version`, reuse it. Move the
`createConversation` call in `WidgetShell.tsx:32` to *after* consent.

Legal basis note for whoever writes the ROPA: support chat usually runs on
legitimate interest / contract, not consent. Consent is strictly required
for the optional extras — lead capture, analytics, marketing. Get this
decided before building, because it determines whether the gate blocks the
chat or only the extras. Ask your compliance lead; don't guess.

**B. Chat commands (~2 days, €0).** Extend the existing keyword matcher in
`chat_message_service.py` into a small command router that intercepts
before the RAG call:

| Command | Behaviour |
| --- | --- |
| `/deletemydata` | Confirmation prompt → then purge |
| `/mydata` | Returns a download link to the JSON export |
| `/human` | Immediate handoff (no LLM call) |

Keep the regexes but add Lithuanian equivalents, and — more robustly — put
a **persistent button** in the widget header so this doesn't depend on
phrasing at all.

**C. Deletion endpoint — `DELETE /users/me/data` (~2 days, €0).** Must
cascade across *every* store. `admin/enterprise_admin_service.py:90-190`
already implements this pattern for enterprises — copy the shape, scoped to
one user/session:

1. `chat_messages` by `conversation_id`
2. `conversations` by `user_id`
3. `notifications` (holds `preview_text`)
4. vector store — any conversation-knowledge vectors
5. `conversation_knowledge` collection
6. `pii_token_map` by `session_id` (§1)
7. `auth_tokens`
8. **Write a tombstone to `audit_log`** — the audit record survives the
   deletion by design; that's what proves you complied

The vector-store step must fail loudly rather than log-and-continue (see
§2). A partially-completed erasure that reports success is worse than a
failure, because you'll certify it as done.

**D. Export endpoint — `GET /users/me/export` (~1 day, €0).** Returns JSON
(machine-readable, Art. 20). Pull from all of: conversations, chat_messages,
user profile, consent records, notifications. Reuse the existing Pydantic
response models — most of the serialisation already exists in
`_to_response` methods.

**E. Human escape route (~2 hours, €0).** Put "Talk to a human" in the
persistent disclosure strip from §5. One component, two requirements.

**F. Storage hygiene (~2 hours, €0).** Move the widget conversation ID from
`localStorage` to `sessionStorage`, or give it an explicit expiry timestamp
that matches your retention window. Then the cookieless claim holds up.

---

## 7. Breach Detection (GDPR Art. 33/34)

### What the rule actually means

If data leaks, you have 72 hours to tell the regulator — and the clock
starts when you *become aware*, not when the breach happened. So you need
something that notices unusual access and tells a human, plus a record of
exactly when you found out.

### Current state: 🔴 Absent (all three)

No anomaly detection, no incident records, no alerting channel. There is a
rate limiter (`infrastructure/rate_limit.py`) but it throttles abuse — it
doesn't detect or alert on it.

This section is blocked on §3: with no audit log there is nothing to detect
anomalies *in*. Build §3 first.

### Implementation route

**A. Detection hook (~2 days, €0).** Once `audit_log` exists, add a check
in the audit write path — synchronous, in-process, no new infrastructure:

| Signal | Suggested trigger |
| --- | --- |
| Bulk read | >N document/conversation reads by one actor in 5 min |
| Bulk export | >1 export by the same user in 24h |
| Failed auth spike | >N failures for one account or one IP in 10 min |
| Cross-tenant attempt | Any request where the requested `enterprise_id` ≠ the token's |
| Off-hours admin access | Admin action outside working hours (tune to reality first) |

Start with counters in Mongo. Skip ML — a threshold that fires is worth
more than a model that nobody wired to an alert.

**B. Alert channel (~2 hours, €0).** It must reach a human. Cheapest
options, in order: a **Slack/Discord incoming webhook** (free, phone push
out of the box), or SMTP — `infrastructure/email_invites/sender.py` already
has a working SMTP client to reuse. Do **not** consider "written to
`security.log`" as satisfying this; the requirement is explicitly about
being monitored.

**C. Incident records (~1 day, €0).** New collection:

```
security_incidents
  { _id, detected_at,        # ← "awareness time": when the alert FIRED.
                             #   This starts the 72h clock.
    event_window_start,      # ← when the suspicious activity actually began
    event_window_end,
    signal_type, actor_id, affected_resource_ids: [...],
    severity, status,        # open | investigating | notified | closed
    notified_dpa_at, notes }
```

Keeping `detected_at` and `event_window_*` as separate fields is the whole
point of this requirement — do not collapse them into one timestamp.

**D. Scope queries (~1 day, €0).** The Art. 33 template needs "approximate
number of data subjects affected" *fast*. Add helper queries over
`audit_log`: given an actor and a time window, return distinct
`resource_id`s and distinct affected users. Test that these return in
seconds, not minutes — that's the technical dependency the legal template
rests on.

---

## 8. Multi-Tenancy / Network

### Current state

| Sub-requirement | Status | Evidence |
| --- | --- | --- |
| RBAC enforced in code | 🟡 **Partial** | Real role checks exist: `auth/dependencies.py:42-59` (`require_owner` / `require_admin` / `require_employee` / `require_anonymous`), applied via `Depends` across routers, and platform-admin tokens are cryptographically separated by a distinct secret (`config.py:165-169`) — good. **Gap:** role checks answer "what may this role do", not "does this row belong to this tenant". Every router needs an audited object-level check that the requested resource's `enterprise_id` matches the caller's token. Worth a dedicated per-endpoint pass. |
| Private networking for databases | 🟡 **Partial** | `docker-compose.yml` publishes Mongo on `27017:27017` and Chroma on `8001:8000` to the host — fine for local dev, dangerous if this file is ever reused in production. Chroma supports bearer-token auth and Cloudflare Access headers (`vector_store.py:49-59`), which suggests it's currently reached over the public internet through Cloudflare rather than a private network. |

### Implementation route

**A. Object-level authorization audit (~3 days, €0).** Go endpoint by
endpoint. For each one taking a resource ID, verify the handler checks the
resource's `enterprise_id` against `current_user.enterprise_id` — not just
that the caller holds a role. Add a shared dependency
(`verify_enterprise_access(resource)`) so it's one call per endpoint, and a
test per endpoint asserting a 403 when tenant A requests tenant B's ID.
This is the same class of bug as §2's post-filter; assume it's present
until each route is checked.

**B. Network isolation (~1 day, €0 on Hetzner).** Production compose/deploy
must not publish database ports. Options, cheapest first:

1. **Docker internal network only** — drop the `ports:` block for `mongo`
   and `chroma`; the API reaches them by service name. Free, works today.
2. **Hetzner Cloud private networks** — free with the VMs you're already
   paying for. Bind Mongo/Chroma to the private interface, firewall the
   public one.
3. **MongoDB Atlas free tier (M0)** with IP allowlisting + VPC peering —
   free tier available, though peering needs a paid tier.

Also: `docker-compose.yml` runs Mongo with no authentication at all. Even
on a private network, enable auth — it's the second line of defence when
the first one is a firewall rule someone can mistype.

---

# PART 2 — Non-code changes

These do not belong in the codebase. Route them to legal/compliance —
but note that several have a technical dependency listed above, so the
code work has to land first.

## Documents to produce (legal/compliance owns these)

| Document | What it is | Depends on |
| --- | --- | --- |
| **DPIA** (Art. 35) | A written risk assessment. Required here — AI + large-scale processing of customer conversations sits squarely in the "likely high risk" category. | §1, §2, §3 findings feed the risk register |
| **ROPA** (Art. 30) | A register of what you process, why, on what legal basis, who you share it with, and how long you keep it. | Retention numbers from §3-D; provider list from §4 |
| **DPAs / subprocessor agreements** | Signed contracts with every processor. Current list: **OpenAI** (LLM + embeddings), **Google** (Gemini path), **Groq** (fallback path), **Supabase** (landing-page waitlist), **Hostinger** (SMTP), **Cloudflare** (Access), plus your hosting provider. Each needs a DPA and EU SCCs where non-EU. | §4-A — reduce this list before signing; every provider you remove is one fewer contract |
| **Privacy policy update** | `web/src/app/privacy/page.tsx` is 70 lines and reads as a demo placeholder. It must state the retention periods you actually implement, the AI provider you actually use, and the rights endpoints you actually ship. | §3-D, §4-B, §6 |
| **Art. 33 notification template** | Pre-filled form: nature of breach, categories and approximate number of subjects, likely consequences, mitigation. Keep it where the on-call person can find it at 2am. | §7-D must make the numbers queryable |
| **AI Act Art. 50 disclosure text** | The exact wording for the widget banner, per supported language. | Feeds §5 |
| **Records of consent** | Policy for how long consent records are kept and how withdrawal is evidenced. | §6-A |

## Configuration / account settings (no code, but someone must click it)

- **OpenAI:** enable zero data retention + EU data residency on the API
  account. This is an account setting, not a code change — and not a
  default. Verify it rather than assuming.
- **Google/Groq:** if either path stays enabled, confirm their retention
  terms; otherwise remove them (§4-A) and delete the API keys.
- **Supabase:** confirm the project region is EU (the landing-page waitlist
  stores emails there).
- **Set `FERNET_KEY` in every environment.** Not optional once §1 ships —
  see the blocker note in §1 Step 3.

## Organisational

- **Name a DPO or a responsible person.** Not necessarily a formal DPO
  appointment, but someone owns the 72-hour clock.
- **Who receives the §7-B alerts, and what do they do at 2am?** A webhook
  firing into an unwatched channel satisfies nothing.
- **Decide the retention periods** (§3-D) as a business decision, then
  implement them. The number in the privacy policy is the number you'll be
  held to.
- **Decide the legal basis for chat processing** (§6-A) before building the
  consent gate — it changes what the gate blocks.

## Known open dependency — do not build yet

The **Feb 2027 watermark-detection interoperability standard** is not
finalised by CEN-CENELEC. Implement marking (§4-D) and leave any
detection/interoperability API as a documented stub. Building against a
draft spec is wasted work.

---

# Suggested sequencing

| Phase | Work | Why this order |
| --- | --- | --- |
| **0 — this week** | §2 pre-filter fix · §5 disclosure banner · §4-A kill the Groq fallback · make `FERNET_KEY` mandatory | Highest risk-to-effort ratio. All four are small diffs. §2 is a live leak; §5 is a legal obligation already in force. |
| **1 — weeks 2-3** | §3 audit log + TTL retention indexes | Everything else depends on the audit log existing |
| **2 — weeks 4-5** | §1 PII masking (chat path first, then ingestion) | Biggest single piece of work; needs the vault + TTL from Phase 1 |
| **3 — week 6** | §6 user rights (delete, export, consent, human escape) | Needs §1's vault and §3's tombstones to be complete |
| **4 — week 7** | §7 breach detection + alerting | Needs §3's audit log to have data in it |
| **5 — ongoing** | §8-A object-level authz audit · §8-B network isolation · §4-B EU model migration | Steady work, no hard blockers |
| **Deferred** | §4-D watermarking | Art. 50(2) applies from **2 Dec 2026**. Revisit after Phase 3; likely resolved by metadata marking rather than a model migration. |

**Total new vendor spend across every recommendation above: €0.** The only
cost items are optional — EU-hosted inference (which is *cheaper* than the
current OpenAI setup if you move to Mistral or Scaleway), and self-hosted
GPU inference (~€200+/mo) which is only justified if statistical
watermarking becomes mandatory for you.
