# Epic 02 — Multilanguage assistant replies - DONE

> **Sequence:** second. Depends on nothing. **Blocks epics 03 and 04.**
> **Decisions:** D8–D12 in `00-plan.md`. **Paths are repo-root relative.**

## Why

Language support in EuroBot is half-built and quietly broken.

`default_language` is a two-value enum whose members are the long English words
`"english"` and `"lithuanian"`, and those strings are what sits in MongoDB. The
same strings are used as prompt tokens, as dictionary keys for every localised
bot message, and — in the widget — as the input to `Intl` locale selection via a
hand-written ternary. Adding a third language means touching all four meanings of
the same string.

Both system prompts hardcode *"Supported answer languages are English and
Lithuanian only."* So even if a registry existed, a third language would fail at
the prompt layer with no error — the model would simply be told not to use it.

And the widget's Lithuanian copy has, as far as the code goes, never activated
in production: `OrgSettingsRepository.get_all` projects only
`{enterprise_id, title, logo}`, so `list_all()` always falls back to English,
and the widget reads its language from exactly that call. The server-side reply
language still works, because `chat_message_service` and `conversation_service`
read the full document — so the bot answers in Lithuanian inside an
English-labelled widget.

Finally, a visitor has no way to choose. Language is inferred from the org
default, with a per-message override only if the visitor explicitly writes
something like "answer in English".

## What this epic is, and is not

**Is:** the language of the assistant's replies, and a way for the visitor to
choose it.

**Is not:** translating any UI. The widget and web UI stay English (plus the
Lithuanian widget catalog that already exists). This was decided explicitly —
see D9. The consequence is recorded in `00-plan.md`: a visitor on a third
language reads English button labels while the bot replies correctly in their
language.

**Is not:** query translation before retrieval. This was considered and dropped
(D9). `text-embedding-3-small` handles cross-language matching in a shared
vector space well enough, and translating every non-default-language question
would have doubled latency and reply cost on every turn, plus required a new
usage counter and a "what language is your knowledge base in" org setting. All
of that is gone.

## Design

### Language registry

New module `api/app/api/infrastructure/languages.py`, extending — not replacing —
the existing two-function `api/app/api/infrastructure/language.py`.

`LANGUAGE_REGISTRY` maps a BCP-47 code to: English name, native name, and Intl
locale. Ships two entries, `en` and `lt`. This is the "connector in code" the
registry is for: adding Polish is one registry entry plus one string catalog,
and nothing else.

`normalize_language()` maps the legacy `"english"` / `"lithuanian"` values to
`en` / `lt`. **No migration script.** The repo has no migration system, and its
established pattern for schema evolution is read-time defaults — every
`_to_response` in `enterprise_settings/service.py` uses `data.get(key, default)`
precisely so existing documents upgrade implicitly. Normalisation goes in the
same place. Writes always store codes.

### String catalogs

Localised bot copy is currently scattered across four dicts in two files:
`GREETING_MESSAGES_BY_LANGUAGE` and `NO_DOCUMENTS_RESPONSE_BY_LANGUAGE` (plus
the internal-mode variant) in `api/app/api/infrastructure/langchain/config.py`,
and `HANDOFF_MESSAGES_BY_LANGUAGE` in
`api/app/api/conversation/chat_message_service.py`. The hardcoded "This
specialist is no longer available" string in
`api/app/api/conversation/conversation_service.py` is not localised at all — a
Lithuanian visitor gets it in English today.

Consolidate all of it into per-language catalogs keyed by code, covering:
greeting variants, handoff copy, "no documentation yet" (customer and internal
variants), and the specialist-unavailable message. The
`DATA_EXPORT_MESSAGES_BY_LANGUAGE` / `DATA_ERASURE_MESSAGES_BY_LANGUAGE` dicts
are **not** migrated — epic 03 deletes them along with the slash commands.

A test asserts every registry code has a complete catalog. This is what makes
D11 real: you cannot register a language and forget its strings, so a visitor
never sees a half-translated conversation.

### Org settings

In `api/app/api/enterprise_settings/models.py`:

- `enabled_languages: list[str]`, max 10, validated against the registry,
  defaulting to `["en"]`.
- `default_language` becomes a registry-validated code rather than a `StrEnum`.
- Cross-field validator: the default must be a member of the enabled list. This
  mirrors the invariant `update_settings` already enforces for the reference-docs
  toggles, where enabling highlights without any doc access is force-corrected.

Follow the seven-step pattern the reference-docs settings established, because
it is the repo's actual convention: model field, `create()` document, an
`if patch.X is not None` block in `update_settings`, a `.get(..., default)` in
`_to_response`, router if the field needs bespoke validation, consumers, and the
`OrgSettingsDataBuilder` in `api/tests/enterprise_settings/steps.py`.

Also add `enabled_languages` and `default_language` to `OrgSettingsPublicResponse`
— the widget needs both to decide whether to render a picker.

**Fix while here:** the `get_all` projection in
`api/app/api/enterprise_settings/repository.py` must include `default_language`
and the new fields. Without it the public bootstrap keeps lying about language.

### Conversation language

Add `language: str` to the conversation document and `ConversationResponse` in
`api/app/api/conversation/conversation_models.py`, seeded from the org default at
creation in `conversation_service.py`.

New `PATCH /conversations/{id}/language`, restricted to the conversation's own
user (the same ownership check `open()` already performs), validating the code
against the org's enabled list.

Storing it on the conversation rather than the message or the browser is what
makes "from that point on" fall out for free, and — critically — it is what the
employee sees: `ConversationResponse` is already the object the inbox renders,
so the assigned agent gets the visitor's chosen language with no extra call and
no extra endpoint. The employee then writes their reply in that language
themselves; nothing auto-translates staff messages.

A new conversation resets to the org default. There is no cross-conversation
memory of the choice.

### Resolution order

`_response_language_for` in `chat_message_service.py` becomes, in order:

1. the conversation's `language` field
2. an explicit in-message request (`detect_explicit_language_request`, unchanged)
3. the org default
4. `detect_supported_language` on the message text — unchanged as the last-resort
   path when settings fail to load

### Prompts

`SYSTEM_PROMPT` and `INTERNAL_SYSTEM_PROMPT` in `langchain/config.py` take the
allowed-language list from the registry instead of the hardcoded sentence. Keep
the existing instruction that the response language is authoritative and that an
explicit request from the customer wins for that turn.

Keep the Lithuanian-specific instruction to refer to the support specialist
exactly as *"klientų aptarnavimo specialistas"* — it exists because the old
substring detector matched on that phrase. Epic 04 replaces that detector with a
verdict marker, at which point the constraint is only about tone, but removing
it before epic 04 lands would break handoff detection.

## Frontend

- Extend the `OrgSettings` interface in `web/src/api/orgSettings.ts`. It is
  currently out of sync with the Pydantic model — missing `logo` and all three
  `allow_*_reference_docs` fields — so bring it into line while adding the
  language fields.
- Language section on the settings screen, admin-only, matching the existing
  hand-rolled pattern in that directory: `useState` per field, `useEffect` to
  load, plain `apiClient` call, replace state with the server response. No
  react-hook-form, no zod, no server actions — none are dependencies.
- The picker itself ships in **epic 03**, inside the settings popup. This epic
  provides the backend, the org configuration UI, and the conversation field.
- Surface `language` as a badge on the inbox row in
  `web/src/components/admin/OrgConversationsView.tsx` and in the reply pane.

## Acceptance criteria

- Registry ships `en` and `lt`; a test fails if any registered code lacks a
  complete string catalog.
- Legacy `"english"` / `"lithuanian"` documents normalise to `en` / `lt` on read;
  no migration script exists.
- Saving settings with a default language outside the enabled list is rejected.
- `GET /org-settings/public` returns `default_language` and `enabled_languages`
  correctly — the projection bug is fixed and covered by a test.
- A conversation carries `language`; `PATCH .../language` changes it; the change
  affects subsequent replies only; the employee sees it on the conversation.
- Both system prompts derive their allowed-language list from the registry.
- No translation call is made anywhere; no new usage counter exists.
