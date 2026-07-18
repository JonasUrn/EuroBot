# CI workflows — all currently DISABLED

Every workflow in this directory is switched off. Nothing runs on push, on pull
request, or on manual dispatch.

## How they are disabled

Two changes per file, both deliberately reversible:

1. **`if: false` on every job.** This is the actual off-switch. A job with
   `if: false` is always skipped, even via *Run workflow* in the Actions tab.
2. **Triggers reduced to `workflow_dispatch:`.** Without this the workflows
   would still be *evaluated* on every push and appear as skipped runs, which
   makes the Actions tab noisy.

Each file's header comment records its original triggers verbatim, so
re-enabling is a copy-paste rather than an archaeology exercise.

## Why disabled rather than deleted

These pipelines target the old three-repo setup — Azure Web App
`cs-support-bot-api`, Docker Hub `cs-support-bot`, a Hetzner VPS. That
deployment story needs a deliberate decision in the monorepo world, not an
accidental one triggered by the first push to `main`.

## They have been repaired for the monorepo

The move from three repo roots to `api/` + `web/` + `landing-page/` broke every
path in every workflow. Rather than leave landmines for whoever re-enables
them, the paths were fixed *while* disabled:

- `defaults.run.working-directory` set to `api`, `web`, or `landing-page`.
- Path filters re-prefixed (`app/**` → `api/app/**`, and so on) — recorded in
  each header comment.
- `cache-dependency-path` re-pointed (`api/requirements.txt`,
  `web/package-lock.json`, `landing-page/package-lock.json`).
- `docker/build-push-action` given `context: ./api`. This one is easy to miss:
  `defaults.run.working-directory` applies only to `run:` steps, **not** to
  `uses:` actions.

None of this has been executed, so treat it as carefully-reasoned but unproven.

## Re-enabling

1. Pick a workflow and read its header comment.
2. Restore the original `on:` block (using the monorepo-corrected paths shown).
3. Delete the `if: false` line from **every** job in the file. Jobs wired with
   `needs:` will not run if any upstream job is still gated.
4. Confirm the required secrets still exist in repo settings — the old repos'
   secrets did **not** travel here. At minimum: `DOCKERHUB_USERNAME`,
   `DOCKERHUB_TOKEN`, `AZURE_WEBAPP_PUBLISH_PROFILE`, `AZURE_CREDENTIALS`,
   `HETZNER_HOST`, `HETZNER_USER`, `HETZNER_SSH_PRIVATE_KEY`,
   `HETZNER_DEPLOY_PATH`, `RENDER_DEPLOY_HOOK`.

## Known issues to resolve before re-enabling deploys

- **`api-deploy-hetzner.yml` has a server-side dependency.** Its SSH script runs
  `cd $HETZNER_DEPLOY_PATH && docker compose -f docker-compose.yml ...`.
  `docker-compose.yml` now lives at `api/`, so the `HETZNER_DEPLOY_PATH` secret
  must be updated to point at `<checkout>/api`. Also, `api/docker-compose.yml`
  now sets `name: eurobot`, so the first post-migration run creates a *new*
  Compose project on that host instead of updating the existing containers.
- **`api-deploy-azure.yml` contains a hardcoded `FERNET_KEY`.** It is a
  throwaway CI test fixture rather than a production secret, but it should
  become a runtime-generated value.
- **`landing-page-lint.yml` has never run.** It is new in the monorepo.
- **No workflow builds either frontend.** `next build` was never in CI for
  `web` or `landing-page`, so a broken production build would not be caught.
  Worth adding when these come back on.
