# Production network isolation + Mongo authentication

**Task:** F2 (second half — network isolation)
**Artifact:** `api/docker-compose.prod.yml`
**Status:** _(not applied / applied on YYYY-MM-DD to <host>)_

---

## The problem this fixes

`api/docker-compose.yml` is the development stack, and it is the only compose
file the (currently disabled) Hetzner deploy workflow would use. On a VPS it
would:

- publish **Mongo on `0.0.0.0:27017` with no authentication** — an open,
  unauthenticated read/write handle on every tenant's data, indexed by Shodan
  within hours;
- publish **Chroma on `0.0.0.0:8001` with no authentication** — the same for
  every tenant's vectors.

`docker-compose.prod.yml` removes both port publications, puts the databases on
an internal Docker network, and turns on Mongo authentication.

> **Docker bypasses UFW.** Docker writes its own iptables rules, so a published
> port is reachable from the internet *even if `ufw` says the port is denied*.
> This is why the fix is "do not publish the port", not "firewall the port", and
> why step 5's external verification is not optional.

---

## Steps

### 1. Generate credentials

On the host, not in a chat window or a ticket:

```bash
openssl rand -base64 33 | tr -d '\n='   # MONGO_ROOT_PASSWORD
openssl rand -base64 33 | tr -d '\n='   # MONGO_APP_PASSWORD
openssl rand -base64 33 | tr -d '\n='   # MONGO_AUDIT_PASSWORD
```

Three distinct passwords. The separation between the app user and the audit user
is what makes the audit log append-only — see
[audit-log-mongo-roles.md](../ops/audit-log-mongo-roles.md).

### 2. Fill in the production `.env`

In `api/.env` on the host:

```
ENVIRONMENT=production

MONGO_ROOT_USERNAME=eurobot_root
MONGO_ROOT_PASSWORD=<generated>
MONGO_APP_USERNAME=eurobot_app
MONGO_APP_PASSWORD=<generated>
MONGO_AUDIT_USERNAME=eurobot_audit
MONGO_AUDIT_PASSWORD=<generated>

DATABASE_NAME=cs_support_bot
AUDIT_DATABASE_NAME=cs_support_bot_audit

FERNET_KEY=<see below>
JWT_SECRET_KEY=<32+ bytes>
ADMIN_JWT_SECRET_KEY=<32+ bytes, different from JWT_SECRET_KEY>
```

`ENVIRONMENT=production` is load-bearing: it turns on the mandatory-secret checks
and the Task F1 provider guard in `validate_startup_config()`. The app refuses to
boot without `FERNET_KEY`, and **losing it makes every encrypted record
unrecoverable** — back it up somewhere other than the host.

```bash
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

Then: `chmod 600 api/.env`.

### 3. Start the stack

```bash
cd api
docker compose -f docker-compose.prod.yml up -d
```

Mongo creates the root user from `MONGO_INITDB_ROOT_*` **only on an empty data
volume**. If `mongo_data` already exists from an unauthenticated run, the
variables are ignored and Mongo starts with no users while `--auth` is on —
which locks you out entirely. In that case: stop the stack, back up the data,
create the users manually against the existing volume (step 4 works for this),
then restart.

### 4. Create the application and audit users

```bash
docker compose -f docker-compose.prod.yml exec mongo mongosh \
  -u "$MONGO_ROOT_USERNAME" -p "$MONGO_ROOT_PASSWORD" --authenticationDatabase admin
```

```javascript
db.getSiblingDB("admin").createUser({
  user: "eurobot_app",
  pwd: "<MONGO_APP_PASSWORD>",
  roles: [{ role: "readWrite", db: "cs_support_bot" }],
});
```

Note what is **not** granted: `eurobot_app` has no role on the audit database at
all. Then create the audit role and user with
`api/scripts/atlas-audit-role.js`, per
[audit-log-mongo-roles.md](../ops/audit-log-mongo-roles.md). The indexes must be
created before the user, because `eurobot_audit` holds only `find` and `insert`
and cannot create them afterwards.

Confirm the separation actually holds:

```javascript
db.getSiblingDB("admin").getUser("eurobot_app"); // roles on cs_support_bot only
```

If `eurobot_app` has any role on the audit database, the append-only guarantee is
decorative and an attacker with the main connection can rewrite history.

### 5. Verify the ports are shut — from another machine

This is the step that proves the work. Run it from a laptop or another VPS,
**not from the host** (from the host, the internal network is reachable and
everything will look wrong-but-fine).

```bash
nc -zv -w 5 <host-ip> 27017    # expect: refused / timed out
nc -zv -w 5 <host-ip> 8001     # expect: refused / timed out
nc -zv -w 5 <host-ip> 443      # expect: succeeded (reverse proxy)
```

And confirm Docker is not publishing them:

```bash
docker compose -f docker-compose.prod.yml ps
# The mongo and chroma rows must show no 0.0.0.0:* mapping.
sudo iptables -t nat -L DOCKER -n | grep -E '27017|8001'   # expect: no output
```

If `nc` connects to 27017, stop and fix it before proceeding — everything else in
this repository's compliance work assumes the database is not directly
reachable.

### 6. Host firewall

Defence in depth, not the primary control (see the Docker/UFW note above):

```bash
sudo ufw default deny incoming
sudo ufw allow 22/tcp
sudo ufw allow 80/tcp
sudo ufw allow 443/tcp
sudo ufw enable
```

The API binds `127.0.0.1:8000` in the prod compose file, so it is reachable only
through the reverse proxy that terminates TLS — not directly, and not in plain
HTTP from outside.

### 7. Backups

An encrypted-at-rest database that is never backed up trades a confidentiality
risk for an availability one. Art. 32(1)(c) asks for both.

- `mongodump` on a schedule, encrypted at rest, stored **off** this host.
- Include `FERNET_KEY` in the secret store, separately from the backups. A
  backup without the key restores nothing.
- Restore-test once. An untested backup is a hypothesis.

---

## Verification checklist

- [ ] `nc` to 27017 from off-host refuses
- [ ] `nc` to 8001 from off-host refuses
- [ ] Mongo rejects an unauthenticated connection
- [ ] `eurobot_app` has no role on `cs_support_bot_audit`
- [ ] `GET /audit-log/verify` returns `valid: true` as an owner
- [ ] App boots with `ENVIRONMENT=production` (proves the F1 provider guard and
      the secret checks passed)
- [ ] `SECURITY_ALERT_WEBHOOK_URL` is set and a test alert arrived — see
      [incident-response.md](incident-response.md)
- [ ] `FERNET_KEY` backed up off-host
- [ ] A backup has been restore-tested

---

## Known remaining gap

**Chroma has no authentication in this configuration.** The container is
unreachable from outside the Docker network, which is the material fix, but any
process on the internal network can read every tenant's vectors without
credentials. The application supports a bearer token
(`CHROMA_AUTH_TOKEN`, read in
`api/app/api/infrastructure/langchain/vector_store.py`); enabling the matching
server-side auth on the Chroma container is worth its own ticket. Tenant
isolation *within* Chroma is already enforced server-side by Task A1.

The deploy workflow (`.github/workflows/api-deploy-hetzner.yml`) remains disabled
(`if: false`) and still references the development compose file. If it is ever
re-enabled, it must be pointed at `docker-compose.prod.yml` first.
