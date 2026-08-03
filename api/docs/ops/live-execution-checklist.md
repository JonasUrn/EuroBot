# Live Execution Checklist - Cloudflare + Azure + Hetzner (Updated)

This checklist matches your current setup:

- Frontend: `flowabot.com` on Vercel
- Backend API: Azure App Service
- Chroma: Hetzner VPS (`204.168.202.146`) behind Cloudflare Tunnel
- Cloudflare Access: Service Token only

## TL;DR

1. Verify Cloudflare DNS and tunnel
2. Verify Hetzner security (cloudflared active + UFW active)
3. Add/confirm GitHub secrets
4. Add/confirm Azure app settings
5. Deploy on `main`
6. Run production checks

---

## 1) Cloudflare DNS and Tunnel

### DNS records in Cloudflare (`flowabot.com`)

- `api` -> `cs-support-bot-api-c0aza2fcftceaedf.swedencentral-01.azurewebsites.net` (CNAME, Proxied ON)
- `chroma` -> created by tunnel route (`chroma.flowabot.com`)

### Tunnel state

On Hetzner, this must be true:

```bash
systemctl status cloudflared
```

Expected: `active (running)`.

### Tunnel config

`/etc/cloudflared/config.yml` should route:

- hostname: `chroma.flowabot.com`
- service: `http://127.0.0.1:8000`

---

## 2) Hetzner Security

Firewall must be active and block public Chroma port.

```bash
ufw status verbose
```

Expected:

- `Status: active`
- `22/tcp ALLOW`
- `8000/tcp DENY`
- default incoming deny

---

## 3) GitHub Secrets (Repository -> Settings -> Secrets and variables -> Actions)

### Required deploy/runtime secrets

- `AZURE_WEBAPP_PUBLISH_PROFILE`
- `DOCKERHUB_USERNAME`
- `DOCKERHUB_TOKEN`
- `CHROMA_HOST` = `chroma.flowabot.com`
- `CLOUDFLARE_ACCESS_CLIENT_ID`
- `CLOUDFLARE_ACCESS_CLIENT_SECRET`
- `MONGODB_URI`
- `DATABASE_NAME`
- `MODEL_PROVIDER`
- `MODEL_NAME`
- `MODEL_API_KEY`
- `EMBEDDING_PROVIDER`
- `EMBEDDING_MODEL`
- `EMBEDDING_API_KEY` (optional; defaults to `MODEL_API_KEY`)
- `FERNET_KEY`
- `JWT_SECRET_KEY`
- `HETZNER_HOST` = `204.168.202.146`
- `HETZNER_USER` = `root`
- `HETZNER_SSH_PRIVATE_KEY`
- `HETZNER_DEPLOY_PATH`

Note: `CLOUDFLARE_ACCESS_CLIENT_ID` value includes the `.access` suffix.

---

## 4) Azure App Service Settings

Azure Portal -> App Service `cs-support-bot-api` -> Configuration -> Application settings.

Set/confirm these values:

- `ENVIRONMENT=prod`
- `DEBUG=false`
- `CORS_ORIGINS=https://app.flowabot.com`
- `CHROMA_HOST=chroma.flowabot.com`
- `CHROMA_PORT=443`
- `CHROMA_SSL=true`
- `CLOUDFLARE_ACCESS_CLIENT_ID=<value>`
- `CLOUDFLARE_ACCESS_CLIENT_SECRET=<value>`
- `MONGODB_URI=<value>`
- `DATABASE_NAME=cs_support_bot`
- `MODEL_PROVIDER=openai`
- `MODEL_NAME=<value>`
- `MODEL_API_KEY=<value>`
- `EMBEDDING_PROVIDER=openai`
- `EMBEDDING_MODEL=text-embedding-3-small`
- `EMBEDDING_API_KEY=<optional value>`
- `FERNET_KEY=<value>`
- `JWT_SECRET_KEY=<value>`

Save and restart app service.

---

## 5) Deploy

> **This step is currently a no-op.** All GitHub Actions workflows are disabled
> (every job gated with `if: false`), so pushing to `main` deploys nothing. See
> [`.github/workflows/README.md`](../../../.github/workflows/README.md) for how
> to re-enable them and what must be fixed first — in particular, the Hetzner
> deploy's `HETZNER_DEPLOY_PATH` secret now needs to point at `<checkout>/api`,
> since `docker-compose.yml` moved into `api/`.
>
> These commands are for a human operator to run. AI agents working in this
> repository must not stage, commit, or push — see the root
> [`AGENTS.md`](../../../AGENTS.md).

Push to `main` (run from the repo root, not from `api/`):

```powershell
cd <path-to>\EuroBot
git add .
git commit -m "Update deployment checklist and deploy config"
git push origin main
```

Watch GitHub Actions for:

- `.github/workflows/api-deploy-azure.yml`
- `.github/workflows/api-deploy-hetzner.yml`

---

## 6) Production Verification

### Health check

```powershell
curl https://api.flowabot.com/health
```

Expected: healthy JSON response.

### Chroma access check

Open `https://chroma.flowabot.com` in browser.

Expected: blocked/401/unauthorized (this is correct).

### End-to-end check

1. Open `https://app.flowabot.com`
2. Send one chat message
3. Confirm retrieval answer comes back

---

## 7) Security Cleanup (Do this after first stable deploy)

Rotate any exposed local credentials and keep production secrets only in:

- Azure App Settings
- GitHub Secrets

Do not keep real production credentials in local `.env` files.
