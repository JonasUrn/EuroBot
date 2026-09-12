# Deploying EuroBot to a Hetzner VM

Merging the PR to `main` triggers the deploy automatically. Do steps 1 to 8
**before** merging, or the first run fails.

You need: the production `.env` file, and the SSH public key you were given,
which must go on the VM so the owner keeps access.

---

## 1. Create the VM

Hetzner Cloud, Ubuntu 24.04. Take the cheapest **CX22** shared vCPU instance,
around €4 a month. That is 2 vCPU and 4 GB, enough for this stack.

Do not take a CAX instance. Those are ARM, and the pipeline builds x86 images
only, so nothing will start.

Add the SSH public key during creation. Note the IPv4 address.

## 2. Install Docker

```bash
curl -fsSL https://get.docker.com | sh
sudo usermod -aG docker $USER
```

Log out and back in.

## 3. Close the firewall

Use the Hetzner Cloud Firewall in the console, not `ufw`. Docker writes iptables
rules directly and bypasses `ufw`.

Allow inbound TCP 22, 80, 443. Nothing else.

## 4. DNS

Four A records at the domain registrar, all pointing at the VM's IPv4:

`api`, `app`, `admin`, and `@` (the apex).

Wait until all four resolve. Caddy needs them to get TLS certificates.

## 5. Put the deploy files on the VM

From the PR branch, copy three files into `~/eurobot` on the VM:

- `api/docker-compose.prod.yml`
- `api/Caddyfile`
- the production `.env`

```bash
mkdir -p ~/eurobot
chmod 600 ~/eurobot/.env
```

## 6. Create the Mongo users

Start Mongo alone first, so it initialises the root user:

```bash
cd ~/eurobot
docker compose -f docker-compose.prod.yml up -d mongo
```

Then create the other two users. The usernames must match `MONGO_APP_USERNAME`
and `MONGO_AUDIT_USERNAME` in the `.env`, and the passwords must match too.

```bash
docker compose -f docker-compose.prod.yml exec mongo mongosh \
  "mongodb://<root user>:<root password>@localhost:27017/?authSource=admin"
```

Inside mongosh, run the contents of `api/scripts/atlas-audit-role.js` after
setting `AUDIT_PASSWORD`, then create the app user:

```javascript
db.getSiblingDB("admin").createUser({
  user: "<app username>",
  pwd: "<app password>",
  roles: [{ role: "readWrite", db: "cs_support_bot" }],
});
```

Full detail: `docs/ops/audit-log-mongo-roles.md`.

## 7. Create the deploy key

GitHub Actions needs its own key to reach the VM:

```bash
ssh-keygen -t ed25519 -C "eurobot-deploy" -f ~/.ssh/eurobot_deploy -N ""
cat ~/.ssh/eurobot_deploy.pub >> ~/.ssh/authorized_keys
cat ~/.ssh/eurobot_deploy
```

The private key goes into the repository secret in the next step. Do not send it
over chat.

## 8. Repository settings

In GitHub, under Settings, Secrets and variables, Actions.

Secrets:

| Name | Value |
| --- | --- |
| `HETZNER_HOST` | VM IPv4 |
| `HETZNER_USER` | your SSH user |
| `HETZNER_SSH_PRIVATE_KEY` | the private key from step 7 |
| `HETZNER_DEPLOY_PATH` | `/home/<user>/eurobot` |
| `GHCR_TOKEN` | a personal access token with `read:packages` |

Variables:

| Name | Value |
| --- | --- |
| `API_DOMAIN` | `api.<domain>` |
| `ADMIN_DOMAIN` | `admin.<domain>` |

Also create an environment named `production` under Settings, Environments, or
the deploy job will not run.

## 9. Merge the PR

This builds three images, pushes them to GitHub Container Registry, and
restarts the stack on the VM. Watch it in the Actions tab.

## 10. Make the packages private

After the first successful build, set all three packages to private. They
inherit repository visibility by default.

## 11. Verify

```bash
docker compose -f docker-compose.prod.yml ps
```

All six services up, Mongo healthy.

From your own machine, not the VM:

```bash
nmap -Pn -p 22,80,443,8000,8001,27017 <VM IP>
```

Only 22, 80 and 443 may be open. If 27017 or 8001 answer, stop and fix the
firewall before going further.

Then open `https://app.<domain>`, `https://admin.<domain>` and
`https://<domain>`, and send one chat message end to end.

---

## Known issue to check on first run

The chat fixes in this PR have never been exercised in a browser. When you send
that first message, confirm the reply appears **once**, not twice. If it appears
twice, report it.
