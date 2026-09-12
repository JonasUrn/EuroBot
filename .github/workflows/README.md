# CI workflows

Checks run on every branch. Deploys run on `main`. Three legacy workflows are
still switched off.

## Active

| Workflow | Runs on | What |
| --- | --- | --- |
| `api-lint.yml` | push (any branch), PR, `workflow_call` | Ruff check + format check on `api/app` and `api/tests` |
| `api-test.yml` | push (any branch), PR, `workflow_call` | pytest against a `mongo:7` service container |
| `web-lint.yml` | push (any branch), PR, `workflow_call` | ESLint + Prettier on `web/src` |
| `landing-page-lint.yml` | push (any branch), PR, `workflow_call` | Same for `landing-page/src` |
| `web-build.yml` | push (any branch), PR, `workflow_call` | `next build` for both frontends, plus the widget bundle |
| `deploy.yml` | push to `main` | Calls all five above, builds three images to GHCR, restarts the stack on the Hetzner VM |

Each check has a `paths:` filter so it stays quiet on commits that cannot
affect it. `deploy.yml` invokes them through `workflow_call` instead, and a
called workflow ignores path filters, so a production deploy always runs the
complete set no matter which directories the merge touched.

There are still **no frontend tests**. `make test-web` prints a notice rather
than running anything, so `next build` is the only automated signal that either
Next.js app compiles. A green pipeline says nothing about whether the UI works.

## What deploy.yml needs

Repository secrets, under Settings, Secrets and variables, Actions:

| Secret | Value |
| --- | --- |
| `HETZNER_HOST` | VM address |
| `HETZNER_USER` | SSH user, must be in the `docker` group |
| `HETZNER_SSH_PRIVATE_KEY` | private half of a key in that user's `authorized_keys` |
| `HETZNER_DEPLOY_PATH` | directory on the VM holding `docker-compose.prod.yml`, `Caddyfile` and `.env` |
| `GHCR_TOKEN` | personal access token with `read:packages`, for the VM-side `docker login` |

Repository variables, same page, Variables tab:

| Variable | Value |
| --- | --- |
| `API_DOMAIN` | `api.<domain>` |
| `ADMIN_DOMAIN` | `admin.<domain>` |

Both variables are baked into the browser bundle at image build time and cannot
be changed afterwards without a rebuild.

On the VM, once: create the deploy directory, copy `api/docker-compose.prod.yml`,
`api/Caddyfile` and `api/production.env.example` into it, then
`cp production.env.example .env && chmod 600 .env` and fill it in. Create the
Mongo users as described in `docs/ops/audit-log-mongo-roles.md`.

Set the three GHCR packages to **private**. The API image carries no personal
data, but a public package publishes the whole source tree.

## Deploy notes

- It uses `api/docker-compose.prod.yml`, never `api/docker-compose.yml`. The
  development file publishes Mongo on `0.0.0.0:27017` and Chroma on
  `0.0.0.0:8001` with no authentication, which on a public VM is an open
  database. The old `api-deploy-hetzner.yml` pulled exactly that file; it has
  been deleted rather than repaired.
- `docker-compose.prod.yml` sets `name: eurobot`, so the first run creates a
  fresh Compose project rather than adopting containers from any older deploy.
- Images are pinned to the commit SHA, not `:latest`, so restarting later
  brings back the same code rather than whatever has been pushed since.
- Docker writes iptables rules directly and bypasses `ufw`, so the firewall
  alone does not prove the database ports are shut. Verify from off the host,
  as described in `docs/compliance/production-network.md`.

## Still disabled

`api-docker-image.yml`, `api-deploy-azure.yml` and
`api-copilot-setup-steps.yml` target the retired Azure Web App / Docker Hub /
Render setup. Each has `if: false` on every job and `on: workflow_dispatch:`
only, so nothing runs, including manual dispatch. Their header comments record
the original triggers with monorepo-corrected paths.

Delete them once the Hetzner deploy has proven itself. Before reusing either
deploy file, note that `api-deploy-azure.yml` still carries a hardcoded
`FERNET_KEY` as a CI fixture, which should become a generated value.
