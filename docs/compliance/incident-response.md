# Breach detection & incident response

**Task:** E1 (anomaly detection + alerting + incident records)
**Regulation:** GDPR Art. 33 (notify the supervisory authority within 72 hours
of *becoming aware*) and Art. 34 (notify affected individuals when the risk is
high).

---

## 0. The one thing that must be filled in

Art. 33's clock starts when the organisation becomes aware of a breach — not
when someone gets round to looking. A detector that alerts into a channel nobody
owns does not create awareness, it creates a paper trail showing you could have
known.

| Role | Name | Contact |
| --- | --- | --- |
| Owns the 72h clock | _________________ | _________________ |
| Backup / out of hours | _________________ | _________________ |
| Supervisory authority | State Data Protection Inspectorate (VDAI), Lithuania | <https://vdai.lrv.lt> |

**Until the first row is filled in, Task E1 is not complete regardless of what
the code does.**

---

## 1. Set up the alert channel

> **This is also in the UI.** The **EuroBot control** panel
> (`admin.localhost:3000`, platform-admin login) has a **Breach alerting** card
> showing whether the webhook is configured, the active thresholds, and a
> **Send test alert** button. Set it up there — the steps below are the same
> ones, kept here for reference and for anyone without panel access.

Alerts go to a Slack or Discord incoming webhook. Both are supported; the code
detects which from the URL host, so there is nothing else to configure.

### Slack

1. <https://api.slack.com/apps> → **Create New App** → *From scratch*.
2. Name it `EuroBot Security`, pick the workspace.
3. **Incoming Webhooks** → toggle **On** → **Add New Webhook to Workspace**.
4. Choose a channel. Use a **dedicated** channel (`#eurobot-security`), not a
   general one — this channel must stay quiet enough that a message in it is
   worth reading.
5. Copy the `https://hooks.slack.com/services/...` URL.

### Discord

1. Server settings → **Integrations** → **Webhooks** → **New Webhook**.
2. Pick the channel, **Copy Webhook URL**
   (`https://discord.com/api/webhooks/...`).

### Wire it up

Set in the production `.env`:

```
SECURITY_ALERT_WEBHOOK_URL=https://hooks.slack.com/services/...
```

Treat the URL as a secret: anyone holding it can post to the channel.

**If it is unset, alerts are logged and nothing else.** Incidents are still
recorded, with `alert_delivered: false` — so the gap is visible in the data
rather than looking like an absence of incidents. Check for that field before
concluding a quiet channel means a quiet system.

### Verify it

Do this once, on the real deployment. An alerting path that has never fired is
an assumption, not a control.

The quick check is **Send test alert** in the control panel, which posts a
harmless message and creates no incident record. To exercise the real detection
path end to end:

1. Attempt a login with a wrong password 11 times (default threshold: 10 in 5
   minutes).
2. Confirm one message arrives in the channel.
3. Attempt 10 more. Confirm **no second message** arrives (15-minute cooldown)
   but `observed_count` on the open incident increases — visible in
   **Settings → Security** as the workspace owner, or `GET /security-incidents`.

---

## 2. What is detected

Counters live in the API process (`api/app/api/security/detector.py`), modelled
on the existing rate limiters. No new infrastructure.

| Signal | What it counts | Default threshold | Env var |
| --- | --- | --- | --- |
| `bulk_read` | `document.read`, `document.list`, `conversation.read_history`, `pii.rehydrate` by one actor | 100 / 5 min | `SECURITY_BULK_READ_THRESHOLD`, `SECURITY_BULK_READ_WINDOW_SECONDS` |
| `repeated_export` | `data.export` (Art. 15 exports) | 3 / 60 min | `SECURITY_REPEATED_EXPORT_THRESHOLD`, `SECURITY_REPEATED_EXPORT_WINDOW_SECONDS` |
| `failed_auth_spike` | failed `auth.login` / `auth.admin_login` | 10 / 5 min | `SECURITY_FAILED_AUTH_THRESHOLD`, `SECURITY_FAILED_AUTH_WINDOW_SECONDS` |
| `cross_tenant_attempt` | `access.cross_tenant_denied` | **1** | not configurable |
| `off_hours_admin` | any platform-admin action outside working hours | **1** | `SECURITY_WORKING_HOURS_START`, `SECURITY_WORKING_HOURS_END`, `SECURITY_OFF_HOURS_TIMEZONE` |

`cross_tenant_attempt` fires on a **single** occurrence deliberately. Every
legitimate caller stays inside its own tenant, so this signal should never fire
in normal operation — a threshold above 1 would mean tolerating some amount of
tenant-boundary probing as normal.

### Tuning

The numbers were chosen without production traffic to calibrate against, and are
deliberately loose. An alert channel that cries wolf gets muted, and a muted
channel is worse than no detector.

After the first month:

1. `GET /audit-log` as an owner; look at the busiest legitimate actor's read
   rate over a 5-minute window.
2. Set `SECURITY_BULK_READ_THRESHOLD` to roughly **3×** that, not 1.1×. Support
   staff have genuinely spiky days.
3. Leave `cross_tenant_attempt` and `off_hours_admin` at 1.
4. Re-check after any change in how the product is used (a new bulk-export
   feature, a new integration).

Note: counters are **per API worker process**. With N workers the effective
threshold is up to N× the configured value. With a single container this is
moot; if the API is ever scaled out, move the counters to Redis.

---

## 3. When an alert fires

### Within minutes

1. **Open the incident.** **Settings → Security** in the workspace, as the
   owner. Each incident expands to show the account involved, the activity
   window, and the scope counts, with the remaining Art. 33 hours shown for
   high-severity signals. (Equivalent API: `GET /security-incidents`.)
2. **Decide: real or noise?**
   - `cross_tenant_attempt` → treat as real until proven otherwise.
   - `failed_auth_spike` from one actor → usually a forgotten password; check
     whether it later succeeded.
   - `bulk_read` → check whether the actor is a known staff account doing known
     work.
   - `off_hours_admin` → confirm with the admin directly, out of band. Do not
     ask in a channel the attacker may be able to read.
3. **If real, contain first.** Revoke the actor's sessions, disable the account,
   rotate the credential. Containment is not a breach notification and does not
   need legal sign-off.

### Establishing scope

Expanding an incident in **Settings → Security** loads this automatically.
Directly:

```
GET /security-incidents/{incident_id}/scope
```

Returns, for the incident's event window:

- `total_records` — audit events by that actor
- `distinct_resources` — how many distinct records were touched
- `distinct_enterprises` — how many tenants
- `records_by_resource_type` — the breakdown

**Counts only, never identifiers.** Naming affected individuals here would make
the breach record a second copy of the data that may have been breached. If the
identifiers are genuinely needed for an Art. 34 notification, query the audit
log directly under its existing RBAC.

`detected_at` is the awareness timestamp and is **set once**. Continuing
activity extends `event_window_end` and increments `observed_count` on the same
incident; it never restarts the clock. Do not open a second incident for the
same actor and signal — that would reset the deadline you are being held to.

### The 72-hour decision

Art. 33 requires notifying the supervisory authority **unless the breach is
unlikely to result in a risk** to individuals' rights and freedoms.

```
Was personal data actually accessed, altered, lost or disclosed?
├─ No (attempt blocked, e.g. cross_tenant_attempt refused by the 403)
│    → No Art. 33 notification. Record the incident and the reasoning. Keep it.
└─ Yes
     ├─ Was it effectively unintelligible to the attacker?
     │  (encrypted at rest with keys uncompromised; or masked — note that chat
     │   transcripts are stored masked per Task C1, and the PII vault expires
     │   after 24h)
     │    → Likely no Art. 34 individual notification; Art. 33 still applies
     │      unless risk is genuinely unlikely. Document the assessment.
     └─ No → Notify VDAI within 72h of detected_at.
          └─ High risk to individuals? → Also notify them directly (Art. 34),
             without undue delay.
```

Whichever branch you land on, **write down the reasoning and keep it**. Art. 5(2)
accountability means a decision not to notify must be as documented as a
decision to notify.

Note the masking angle: because Task C1 stores chat content masked and the
token↔value vault expires after 24 hours, a database disclosure older than that
window exposes placeholder tokens rather than personal data. That is a material
argument in the "unintelligible" branch — but it applies to stored transcripts,
not to the vault itself while it is live, and not to documents or user profiles.

### After

- Record the outcome against the incident.
- If the threshold was wrong in either direction, change it (section 2).
- If the signal did not exist, add it — `signals_for()` in
  `api/app/api/security/service.py` is the mapping from audit action to signal.

---

## 4. What incident records are, and are not

- Stored in `security_incidents` in the **main** database (not the audit
  database — that connection is scoped to insert+find on `audit_log` alone).
- **No TTL, ever.** Like the audit log, an incident record is the evidence that
  Art. 33 was handled, so it must outlive the data it describes. Note its
  absence from `_retention_seconds()` in
  `api/app/api/infrastructure/indexes.py` — that omission is the decision.
- `extra="forbid"` on the model: identifiers, counts, statuses and timestamps
  only. No message content ever enters an incident record or an alert message —
  a chat channel has far weaker access control than the database.
- Detection failures never break the audited operation. `audit.record()` is used
  on the erasure and delete paths precisely so a failure aborts the request; a
  detector bug must not turn "could not evaluate a heuristic" into "the user's
  erasure failed".

---

## Related

- `docs/compliance/production-network.md` — closing the database ports
- `docs/compliance/openai-eu-residency.md` — processor configuration
- `docs/ops/audit-log-mongo-roles.md` — the scoped audit DB user
- Art. 33 notification template — **not yet written**; needs legal input. The
  scope query above supplies the "categories and approximate number of data
  subjects and records concerned" that the template requires.
