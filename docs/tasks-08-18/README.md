# Tasks — 2026-08-18

Four sequenced epics from a planning session on 2026-08-18. Every design
decision was confirmed with the user during that session, not assumed; the full
decision log with rationale is in [`00-plan.md`](00-plan.md).

All four epics are implemented and marked ` - DONE`. See
[Outcome](#outcome) for the two questions the plan deliberately left open and
how they were resolved.

## Read order

| # | Epic | Depends on | What it does |
|---|---|---|---|
| — | [`00-plan.md`](00-plan.md) | — | Context, the 16 numbered decisions, verification plan. **Read first.** |
| 01 | [`01-agent-compliance-instructions.md`](01-agent-compliance-instructions.md) | nothing | Propagates the GDPR / EU AI Act rule across all nine agent instruction files and generalises the precedence clause beyond Git policy. Docs only. |
| 02 | [`02-multilanguage-assistant-replies.md`](02-multilanguage-assistant-replies.md) | nothing | BCP-47 language registry, per-language string catalogs, org enabled-language list, `language` field on the conversation, registry-driven prompts. No UI translation, no query translation. |
| 03 | [`03-rights-and-settings-popup.md`](03-rights-and-settings-popup.md) | 02 | Removes `/human`, `/mydata`, `/deletemydata`; replaces them with a settings popup in the widget, the customer web chat and the staff profile. Carries the language picker. |
| 04 | [`04-escalation-modes-and-handoff-hardening.md`](04-escalation-modes-and-handoff-hardening.md) | 02, 03 | The original request: optional human handoff with an AI-only fallback message, a reliable "cannot answer" verdict, and four verified fixes to assignment. |

01 is independent and can ship in parallel with anything. 02 → 03 → 04 is a
real chain: 04's per-language fallback messages need 02's registry, and 04
should not have to reason about slash commands that 03 deletes.

## Convention

Same as [`docs/compliance/jira-tasks.md`](../compliance/jira-tasks.md): mark a
task ` - DONE` when it is finished and verified. `AGENTS.md` item 8 already
references that rule.

## Before implementing

Read [`AGENTS.md`](../../AGENTS.md) — in particular the Git policy (agents never
stage, commit or push) and working-style item 2, which requires assessing every
change for GDPR and EU AI Act compatibility and surfacing conflicts **before**
editing. Epic 01 exists to make that rule visible everywhere; the rule itself
already applies.

Two things in `00-plan.md` are deliberately left open for the implementer to
raise rather than decide silently: whether the widget's prominent *Talk to a
human* strip button survives alongside the popup entry, and the recorded
consequence of shipping English UI labels to visitors whose bot replies are
localised.


## Outcome

Implemented 2026-08-18 across four commits on `human-employee-handoff-hardening`,
one per epic. Verification at each commit: `ruff check`, `ruff format`,
`pytest` (763 passing at the end), `npm run build`, and `make build-widget`
where widget source changed.

The two questions left open for the implementer, resolved as the docs' own
default rather than silently:

- **The widget's prominent *Talk to a human* strip button is kept** alongside
  the popup entry. Burying the human escape hatch in a gear menu is worse UX,
  and both hide together in AI-only mode, so the strip button costs nothing in
  the case it was questioned for. Removing it remains a one-line change.
- **UI copy is still untranslated**, per D9. The consequence recorded in
  `00-plan.md` stands: a visitor whose bot replies are in a language other than
  English or Lithuanian reads English button labels, including *Delete my
  data*. Registering a third language does not change that on its own —
  `web/src/widget/WidgetShell.tsx` carries chrome for `en` and `lt` only and
  falls back to `en`. Nothing here is a legal certification.

Two things worth knowing before building on this:

- `make lint-web` / `make format-check-web` fail on a Windows checkout with
  ~2100 CRLF errors on a clean tree, before any change. `.gitattributes`
  normalises to LF at commit, so the committed tree is fine; the local prettier
  run is not. `npm run build` (which typechecks) is the meaningful local gate.
- **No frontend tests exist**, so every UI claim in these epics rests on
  typechecking and the manual flow in `00-plan.md` §Verification, which has not
  been walked end to end against a running stack.
