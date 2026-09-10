# Audit log — Mongo roles and append-only enforcement

The audit log (Task B1) has to be append-only. Mongo has no "append-only
collection" flag, so the guarantee comes from credentials: the connection that
writes audit records is *incapable* of updating or deleting them, and the
connection that handles everything else cannot touch the audit collection at
all.

## Why the audit log is a separate database

Both databases live in the **same cluster**. Nothing here needs a second Atlas
cluster or a second connection host — Atlas database users are cluster-scoped
with per-database role grants.

The split exists because Mongo grants privileges per database or per collection,
with no "everything except X" form. If `audit_log` sat inside
`cs_support_bot`, the main application user could not simply hold
`readWrite@cs_support_bot`; it would need a custom role enumerating all thirteen
other collections, and that role would silently fall out of date the first time
someone added a collection and forgot to update it.

With the log in its own database:

| User | Grant | Can it modify the audit log? |
| --- | --- | --- |
| `eurobot_app` | `readWrite@cs_support_bot` | No — it has no role on the audit DB at all |
| `eurobot_audit` | `auditAppendOnly@cs_support_bot_audit` (`find` + `insert` on `audit_log`) | No — `update`/`remove` are not granted |

There is no credential in the running application that can alter a record once
written. Code execution in the API process does not change that.

## Setup

Run once per cluster, connected as a user with `userAdmin` on the cluster:

```bash
mongosh "<admin connection string>" \
  --eval 'var AUDIT_PASSWORD="<generated password>"' \
  api/scripts/atlas-audit-role.js
```

The script creates the indexes first, then the role, then the user — in that
order, because `eurobot_audit` cannot create indexes afterwards (`createIndex`
is not one of its two granted actions).

The user is created in `admin`, not in the audit database, because every
connection string here authenticates with `authSource=admin`. The role it holds
is still defined on the audit database and still grants only `find` and
`insert`.

Create the main application user the same way:

```javascript
db.getSiblingDB("admin").createUser({
  user: "eurobot_app",
  pwd: "<generated password>",
  roles: [{ role: "readWrite", db: "cs_support_bot" }],
});
```

On the self-hosted Compose stack the connection strings are built by
`docker-compose.prod.yml` from `MONGO_APP_USERNAME` / `MONGO_APP_PASSWORD` and
`MONGO_AUDIT_USERNAME` / `MONGO_AUDIT_PASSWORD`, so the usernames in `.env` must
match the ones created here. Passwords go into the URI without
percent-encoding, so use only characters that are safe there --
`python -c "import secrets; print(secrets.token_urlsafe(32))"` is a good source.

On Atlas, set the URIs yourself:

```
MONGODB_AUDIT_URI=mongodb+srv://eurobot_audit:<password>@<cluster>/?retryWrites=true&w=majority&authSource=admin
AUDIT_DATABASE_NAME=cs_support_bot_audit
```

Finally — and this is the part that is easy to skip — confirm the main
application user has **no** role on `cs_support_bot_audit`. Without that, an
attacker just uses the main connection and the whole arrangement is decorative.

```javascript
// Should list roles only on cs_support_bot:
db.getSiblingDB("admin").getUser("eurobot_app")
```

## Local development

Mongo in `api/docker-compose.yml` runs without authentication, so there is
nothing to scope. `MONGODB_AUDIT_URI` is left empty and falls back to
`MONGODB_URI`; the audit log is simply a second database on the same local
instance, and `ensure_indexes()` creates its indexes at startup.

Enforcement in dev is therefore application-level only:

- `AuditRepository` (`api/app/api/audit/repository.py`) exposes `insert` and
  read methods and nothing else. It deliberately does not subclass
  `BaseRepository`, whose `update`/`delete` would otherwise be inherited. A test
  asserts no mutating method exists on it.
- Every record carries a `prev_hash` chain, so an edit made directly in mongosh
  is still detected by `GET /audit-log/verify` regardless of credentials.

Enabling authentication on the dev Compose stack is Task F2.

## What the hash chain adds

Credentials stop the application from rewriting history. They do not stop
someone with database-admin access. The chain covers that case: each record's
SHA-256 covers its own fields plus the previous record's hash, per
`chain_id` (one chain per tenant, plus `__platform__` for platform-admin
actions and unattributable login failures).

Editing a record breaks its own hash. Deleting one breaks both the `seq` run and
the following record's `prev_hash`. `GET /audit-log/verify` (owner, own tenant)
and `GET /admin/audit-log/verify` (platform admin, any chain) walk the chain and
report the first `seq` that fails.

## Retention

The audit log has **no TTL index**, deliberately — it is the record that other
data was deleted, so it must outlive what it describes.
`ensure_indexes()` never creates a TTL on it and there is a test asserting so.
The retention window for the log itself (12 vs 24 months) is an open policy
question; enforcing it will need an explicit, audited purge job, not a TTL.
