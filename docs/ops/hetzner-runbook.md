# Hetzner deployment handoff

Status checked 2026-09-12. Server: `178.104.2.48`, Ubuntu 26.04,
4 vCPU / 8 GB. Deployment directory: `/opt/eurobot`.
The running images were built on the server from PR #9 base commit
`ed7bdbf7b28d04e67bcaa6f75a1f4b75e1c55211`, tagged `ed7bdbf-local`.
Deployment/configuration fixes are included in this branch.

## Live services

- `https://flowabot.com`: landing page; `www` redirects here.
- `https://app.flowabot.com`: company/customer app.
- `https://admin.flowabot.com`: platform admin.
- `https://api.flowabot.com`: backend (`/openapi.json` is a health probe;
  the bare API root returning 404 is expected).
- Caddy handles HTTPS and certificate renewal. Only 80/443 are published by
  Docker; SSH uses 22. Mongo, Chroma and application ports are private.
- Owner confirmed the Hetzner firewall is attached and server backups enabled.
  Cloud-console attachment was not independently verified.
- Hostinger mail DNS was preserved. Server SMTP uses port 587 + STARTTLS.

```sh
cd /opt/eurobot
docker compose --env-file .env --env-file images.env -f docker-compose.prod.yml ps
docker compose --env-file .env --env-file images.env -f docker-compose.prod.yml up -d --wait
```

Always include both environment files. Do not use the private override on the
public deployment. Never use `down -v`: it deletes database volumes. The `.env`
is mode 600 inside a mode 700 directory. Use `config --quiet` for validation;
plain `config` expands and prints secrets. Never commit credentials.

## Automatic GitHub deployment

`.github/workflows/deploy.yml` runs on pushes/merges to `main` and manual
workflow dispatch. It runs checks, builds three images, pushes to GHCR, copies
Compose/Caddy configuration, pulls SHA-tagged images and waits for health.
Image references are persisted in `images.env`; the preceding version is kept
in `images.previous.env`. No image pruning is performed during deployment.

Already configured and read back from GitHub:

- Secrets: `HETZNER_HOST`, `HETZNER_USER`, `HETZNER_DEPLOY_PATH`,
  `HETZNER_SSH_PRIVATE_KEY`.
- Variables: `API_DOMAIN=api.flowabot.com`,
  `ADMIN_DOMAIN=admin.flowabot.com`.
- Dedicated deploy key tested successfully; SSH PTY/forwarding disabled.
- GHCR uses the short-lived `GITHUB_TOKEN` (`packages:write` for build,
  `packages:read` for deploy). No personal registry token is needed.

**Before merging:** the repository owner must verify/create the `production`
GitHub environment. The connected non-admin account received HTTP 404 when
attempting to create it. Check repository plan support if unavailable.
The first actual Actions deployment still needs to be watched and validated;
YAML parsing is not evidence of an end-to-end workflow run. This branch push
alone does not deploy: the deployment trigger is `main`.

## Validation and remaining checks

- Backend: **763 tests passed** against an isolated test Mongo database;
  two warnings included a pytest cache-permission warning. Production app lint
  passed and 127 files passed formatting.
- API, web and landing images built successfully. Operations scripts passed
  lint/format; Compose and workflow YAML validation passed.
- Public HTTPS and API CORS passed. Login/landing/admin pages rendered.
- Supplied admin credentials authenticated over public HTTPS from Hetzner;
  protected enterprise listing returned 200 and audit-chain verification passed.
- This Mac still failed to resolve `api.flowabot.com` after a DNS cache flush;
  the browser login consequently showed `Failed to fetch`. Hetzner resolved it.
  Recheck local DNS propagation before diagnosing this as an application bug.
- Hostinger accepted a deployment test email to `support@flowabot.com`.
  Inbox receipt remains unconfirmed.
- There are no company workspaces in the fresh database. Create a workspace and
  upload a representative knowledge document to test live retrieval/streaming
  chat, widget embedding and normal company login. Supabase waitlist submission
  also remains untested. Do not describe these flows as verified.
- Consistent backup and isolated recovery drill passed; see below.

## Backups

Hetzner server backups are enabled according to the owner. Console access was
not available to independently verify attachment or backup status. They cover
the server disk, not separately attached Hetzner Volumes. Current Docker data
is on the server disk.

`eurobot-backup.timer` runs at 03:15 UTC daily. It stops API/Mongo/Chroma,
archives their database volumes and deployment configuration, then starts only
the services that were running. This causes a brief maintenance interruption
(about 10 seconds for the first empty-database backup; grows with data size).
The last seven successful archives are kept in `/opt/eurobot/backups`.
Archives contain secrets and customer data: keep root-only permissions. These
local archives become off-server copies only when captured in Hetzner backups.
They are not an independently managed off-site backup destination.

```sh
systemctl start eurobot-backup.service
systemctl show eurobot-backup.service -p Result -p ExecMainStatus
systemctl list-timers eurobot-backup.timer
journalctl -u eurobot-backup.service --no-pager
cd /opt/eurobot && python3 hetzner-restore-check.py
```

The recovery drill restores into temporary containers with no network access or
published ports, verifies Mongo authentication/audit indexes and Chroma's
heartbeat, then removes only those temporary containers and files. The initial
drill used fresh databases; repeat after representative data is available.

Supabase waitlist data is external and is not included. Confirm its backup
arrangements separately. Backup failure alerts are not yet connected to an
external monitoring service; check the systemd result and archive age.

## Recovery and rollback

For an image rollback, inspect `images.previous.env`, then use it instead of
`images.env` with the same Compose command. After a successful rollback, save
the selected image references as `images.env`. Never roll back across an
incompatible database migration without a matching database recovery plan.

For data recovery, use a replacement server or stop all writers first. Extract
the selected archive into a private staging directory. Restore each
`volumes/<volume-name>` directory into its matching empty Docker volume,
preserving ownership; restore `config/` files to `/opt/eurobot`. Use the same
Mongo/Chroma image versions and recovered secrets, then verify database access,
indexes, vector retrieval and the application before exposing traffic. Do not
overlay a backup onto a running database. Keep the original server/data until
the replacement is verified. Caddy certificates can be reissued once DNS works.
