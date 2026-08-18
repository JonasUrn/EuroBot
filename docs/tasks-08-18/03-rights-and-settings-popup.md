# Epic 03 — Rights and settings popup, slash commands removed - DONE

> **Sequence:** third. **Depends on epic 02** (language picker needs the registry
> and the conversation language field). **Blocks epic 04** (which must not have
> to reason about `/human` still existing).
> **Decisions:** D13, D14 in `00-plan.md`. **Paths are repo-root relative.**

## Why

GDPR data-subject rights are currently exercised by typing a slash command into
the chat box. `/mydata` and `/deletemydata` are matched on the whole message,
intercepted before masking and before persistence, and answered with a directive
the client acts on by calling `/users/me/export` or `/users/me/data`. `/human`
works the same way for escalation.

Three problems with that as the primary route.

**Discoverability.** Nothing tells a visitor these commands exist. For an
anonymous widget visitor they are the *only* route to their rights — there is no
account, no settings page, nothing. A right nobody can find is not meaningfully
facilitated, which is what Art. 12(2) asks for.

**Coverage.** Logged-in customers in the web app at `/[organization_id]/chat` and
`/chat` have no rights UI at all — `web/src/components/sidebar/Sidebar.tsx` has
logout and nothing else. Staff have none either, and staff are data subjects
too: their account and message data is covered by Art. 15 and 17 exactly like a
customer's.

**Language.** The command replies live in `DATA_EXPORT_MESSAGES_BY_LANGUAGE` and
`DATA_ERASURE_MESSAGES_BY_LANGUAGE` — English and Lithuanian only. Once a third
language is registrable (epic 02), a visitor typing `/deletemydata` would get
English legal copy. Moving rights to buttons removes that class of problem
instead of translating it.

The widget already has the right idea: it renders *Your data* / *Download my
data* / *Delete my data* buttons inline in the message list. This epic
consolidates that into a proper popup, adds the missing surfaces, and retires
the commands.

## What gets deleted

From `api/app/api/conversation/chat_message_service.py`:

- the constants `COMMAND_HUMAN`, `COMMAND_MY_DATA`, `COMMAND_DELETE_MY_DATA`
- `DATA_EXPORT_MESSAGES_BY_LANGUAGE`, `DATA_ERASURE_MESSAGES_BY_LANGUAGE`
- `_match_command` and `_handle_command`
- the command interception block at the head of `stream_assistant_response`

From `api/app/api/conversation/chat_message_models.py`: retire
`AnswerType.DATA_EXPORT_OFFER` and `AnswerType.DATA_ERASURE_OFFER`.

Stop emitting `AuditAction.RIGHTS_COMMAND`. **Keep the enum member** — the audit
log is append-only and hash-chained, and historical records referencing it must
still deserialise. Removing the member would break replay of the existing chain.

Delete `api/tests/conversation/test_rights_commands.py`. Its
`TestLithuanianHandoffPhrases` class covers `_is_live_support_request`, which
survives — move those cases into `api/tests/conversation/test_chat_message_service.py`
rather than losing them.

Frontend: `ChatContext.tsx` currently branches on `data_export_offer` /
`data_erasure_offer` in `onComplete` before deciding whether something is a
handoff proposal. That branch goes away, which simplifies the handoff detection
epic 04 has to modify.

## What does not change

`GET /users/me/export`, `POST /users/me/data/erasure-token` and
`DELETE /users/me/data` are untouched. They were always where authorization, the
actual work, and the audit record lived — the commands only ever emitted a hint
for the client to call them. The rate limiter on those routes stays.

The export's Art. 50(2) `ai_disclosure` preamble, injected client-side in
`WidgetShell.tsx` before the blob is written, moves with the button into the
shared component. It must not be dropped: it is the thing that tells a person
opening the file which turns a machine produced.

## The human-request button

`/human` is removed as a command, but escalation is not. It becomes an explicit
button that calls the existing `POST /conversations/{id}/open`, which is what the
widget's confirm dialog already does today.

The regex path `_is_live_support_request` **stays**. A visitor typing "connect me
to a person" is expressing intent in ordinary language, and that should keep
working whether or not they find a button. Epic 04 makes both routes respect the
escalation mode.

**Open assumption, decide during implementation:** the widget's prominent *Talk
to a human* button in the AI-disclosure strip is retained alongside the popup
entry, on the grounds that burying the human escape hatch in a gear menu is worse
UX. If you want the strip button gone, it is a one-line removal.

## The popup

New shared component, `web/src/components/settings/UserSettingsPopover.tsx`,
mounted in three places. Contents vary by surface:

| Entry | Widget | Customer web chat | Staff profile |
|---|---|---|---|
| Language picker | yes | yes | no |
| Talk to a human | yes | yes | no |
| Download my data | yes | yes | yes |
| Delete my data | yes | yes | yes |
| Remember chats toggle | yes | no | no |

The language picker renders only when the org has two or more enabled languages
(D12), so single-language installs see no new control. It calls
`PATCH /conversations/{id}/language` from epic 02; when no conversation is open
yet it sets a pending choice applied at creation.

*Talk to a human* hides entirely when the org is in AI-only mode — that switch
arrives in epic 04, so build the popup taking a prop and default it to visible.

*Delete my data* keeps the existing two-step confirm: the erasure-token request
followed by the delete, with the current confirmation dialog copy.

*Remember chats* stays widget-only because it is what promotes the widget token
from sessionStorage to localStorage, and that promotion is the thing the
`chat_history_persistence` consent record authorises. Do not replicate it
elsewhere.

### Mount points

- **Widget** — gear icon in the header of `web/src/widget/WidgetShell.tsx`,
  replacing the inline `widget-rights` row. Styling goes in
  `web/src/widget/widget.css`, which is injected into the shadow root; the popup
  must render inside the shadow root, not portal to `document.body`, or it will
  inherit the host page's styles.
- **Customer web chat** — hung off `web/src/components/sidebar/Sidebar.tsx`.
- **Staff profile** — `web/src/components/admin/AdminDashboard.tsx`, rights only.

### Widget rebuild

`web/public/widget.js` is a committed build artifact. Changing anything under
`web/src/` does not update it. Run `make build-widget` and include the rebuilt
bundle in the change, or live installs keep the old UI.

Note the frozen public contract documented in `web/src/widget/index.tsx`: the
`window.__FLOWABOT_*__` globals, the `#flowabot-widget` host id, and the
`flowabot_widget_token` storage key. The popup must not disturb any of them.

## Acceptance criteria

- Typing `/mydata`, `/deletemydata` or `/human` sends an ordinary chat message
  and gets an ordinary answer — no interception.
- `AuditAction.RIGHTS_COMMAND` is no longer emitted; the enum member survives and
  existing audit chain verification still passes.
- Export and erase work from all three surfaces; the export file still carries
  the `ai_disclosure` preamble.
- Language picker appears only with 2+ enabled languages, and only on customer
  surfaces.
- The Lithuanian live-support phrase tests survive the deletion of
  `test_rights_commands.py`.
- `make build-widget` run and the rebuilt `web/public/widget.js` included.
- Manual: `web/public/test-widget.html` shows the gear, the popup renders inside
  the shadow root, and no rights control is missing relative to today.
