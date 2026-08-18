# api — EuroBot backend

FastAPI backend: auth, conversations, document ingestion, and LangChain RAG over
MongoDB + ChromaDB. Part of the [EuroBot monorepo](../README.md).

**Run everything from this `api/` directory.** `app/config.py` calls bare
`load_dotenv()`, which resolves `.env` relative to the current working
directory — commands run from the repo root will not find `api/.env`.

```bash
cd api && docker compose up      # api :8000, mongo :27017, chroma :8001
```

Docker is the supported path and needs no local Python. The virtualenv section
below is only for running the API outside a container.

## Virtual Environment

### Create
```bash
python -m venv .venv
```

### Activate
Windows:
```bash
.venv\Scripts\activate
```

Linux/Mac:
```bash
source .venv/bin/activate
```

### Install dependencies
```bash
pip3 install -r requirements.txt
```

## Docker

### Build and start
```bash
docker compose up --build
```

Your app will be launched on port 80 - required for Azure deployment

### Start (without rebuild)
```bash
docker compose up
```

### Start in background
```bash
docker compose up -d
```

### Stop
```bash
docker compose down
```

### Stop and remove volumes
```bash
docker compose down -v
```

### View logs
```bash
docker compose logs -f
```

### Rebuild specific service
```bash
docker compose build api
```

## Environment Variables

Copy `example.env` to `.env` and adjust values as needed:
```bash
cp example.env .env
```

### Generating env variables

A few entries in `example.env` are placeholders that each teammate must generate locally — they should never be committed or shared. Below is how to obtain each one.

#### `JWT_SECRET_KEY` (customer token signing key)

A long random secret used to sign customer JWTs. Must be ≥32 bytes.

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Paste the output as `JWT_SECRET_KEY=<value>`.

#### `ADMIN_JWT_SECRET_KEY` (creator-admin token signing key)

A **separate** symmetric key for admin-panel tokens. Must be ≥32 bytes **and different from `JWT_SECRET_KEY`** — the backend asserts both at boot and will refuse to start if either is violated. The isolation is what prevents a leaked customer token from ever passing admin auth, and vice versa.

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Regenerate if you accidentally reuse your `JWT_SECRET_KEY`.

#### `ADMIN_JWT_EXPIRATION_MINUTES` (default 60)

How long an admin session lasts before requiring re-login. 60 minutes is a sensible default; use `30` for tighter security or `240` if you trust your network.

#### `ADMIN_ACCOUNTS` (creator-admin accounts, JSON array)

Lists the creator accounts allowed to log into `admin.flowabot.com`. Each entry contains an email and a **bcrypt** password hash — never a plaintext password.

1. Generate a bcrypt hash for the password (inside the backend venv):

   ```bash
   python -c "import bcrypt; print(bcrypt.hashpw(b'your-strong-password-here', bcrypt.gensalt()).decode())"
   ```

2. Paste it into a JSON array. Single admin:

   ```
   ADMIN_ACCOUNTS=[{"email":"you@flowabot.com","password_hash":"$2b$12$..."}]
   ```

   Multiple admins — same array, comma-separated:

   ```
   ADMIN_ACCOUNTS=[{"email":"a@flowabot.com","password_hash":"$2b$..."},{"email":"b@flowabot.com","password_hash":"$2b$..."}]
   ```

Gotchas:
- Don't wrap the JSON value in outer quotes — python-dotenv parses `.env` literally.
- Dollar signs in hashes are safe inside `.env` but will be expanded by shells if you `echo` the value. Keep it in the file.
- If you hit a JSON parse error at boot, check for stray quotes inside the password — regenerate from a password without `"` characters.
- bcrypt truncates at 72 bytes. Use a password manager: 20+ character random strings, not memorable phrases. This is the highest-value target in the system.

#### `SIGNUP_CODE_TTL_DAYS` (default 14)

How many days a newly generated signup code stays redeemable before expiring. Only affects codes created after the value changes.

#### `REQUIRE_SIGNUP_CODE` (default `true`)

Whether `POST /auth/register` demands a valid single-use signup code. Leave it
at `true` everywhere except your own machine — setting `false` makes company
registration open to anyone who can reach the API.

With `REQUIRE_SIGNUP_CODE=false` the code is neither validated nor consumed, so
you can register test companies without minting codes through
`POST /admin/signup-codes`. The web signup form still shows the field as
required, so type any placeholder value; the backend ignores it.

`MAX_ACTIVE_COMPANIES` still applies when the gate is off — only a real code
carrying `max_active_companies_override` can bypass the cap.

#### `FERNET_KEY` (symmetric encryption key)

```bash
python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
```

#### `MODEL_API_KEY` / `EMBEDDING_API_KEY`

Obtain from the relevant provider's dashboard:
- OpenAI — https://platform.openai.com/api-keys
- OpenRouter — https://openrouter.ai/keys
- Mistral — https://console.mistral.ai/api-keys/

`MODEL_PROVIDER` and `EMBEDDING_PROVIDER` accept only `openai`, `openrouter`,
or `mistral`. `EMBEDDING_API_KEY` is optional and defaults to `MODEL_API_KEY`.

**`openrouter` is development-only.** It brokers requests to arbitrary upstream
hosts worldwide, so no EU data-residency guarantee survives it. The app refuses
to start with it when `ENVIRONMENT=production` — see `validate_eu_providers()`
in `app/config.py`. In production use `openai` with EU data residency enabled on
the account (`docs/compliance/openai-eu-residency.md`) or `mistral`.

#### `SMTP_USERNAME` / `SMTP_PASSWORD` (outbound email)

For Gmail: enable 2FA, then create an **app password** at https://myaccount.google.com/apppasswords and paste it as `SMTP_PASSWORD`. For Hostinger or another provider, use the mailbox credentials it provided.

#### `CORS_ORIGINS` (extend when adding hosts)

Every browser origin that calls this API must be listed. In the monorepo that is
three origins locally — `web` on 3000, the admin panel on its own host, and the
landing page on 3001:

```
CORS_ORIGINS=http://localhost:3000,http://127.0.0.1:3000,http://admin.localhost:3000,http://localhost:3001
```

This is the value in `example.env`. Note that widget origins for customer
domains are **not** listed here — `DynamicCORSMiddleware` resolves those per
enterprise from MongoDB at request time.

### Local Development

Set these in local `.env`:

- `ENVIRONMENT=dev`
- `DEBUG=false` (or `true` only for local debugging)
- `CORS_ORIGINS=http://localhost:3000,http://127.0.0.1:3000`
- `MONGODB_URI=mongodb://localhost:27017`
- `DATABASE_NAME=cs_support_bot`
- `CHROMA_HOST=127.0.0.1` (or `host.docker.internal` when backend runs in docker and chroma runs on host)
- `CHROMA_PORT=8000`
- `CHROMA_SSL=false`
- `CHROMA_COLLECTION_NAME=document_chunks`
- `EMBEDDING_PROVIDER=openai`
- `EMBEDDING_MODEL=text-embedding-3-small`
- `MODEL_PROVIDER=openai`
- `MODEL_NAME=<your model>`
- `MODEL_API_KEY=<your provider key>`
- `EMBEDDING_PROVIDER=openai`
- `EMBEDDING_MODEL=<your embedding model>`
- `EMBEDDING_API_KEY=<optional embedding provider key>`

#### Run ChromaDB locally

Start a local Chroma container:

```bash
docker run -d --name local-chroma -p 8001:8000 chromadb/chroma:latest
```

Use one of these local modes:

- Backend in Docker Compose:
  - `CHROMA_HOST=host.docker.internal`
  - `CHROMA_PORT=8001`
- Backend in local venv (not Docker):
  - `CHROMA_HOST=127.0.0.1`
  - `CHROMA_PORT=8001`

Quick heartbeat check:

```bash
curl http://localhost:8001/api/v2/heartbeat
```

Stop and clean up:

```bash
docker rm -f local-chroma
```

### Production Deployment

Set production values in Azure App Settings and GitHub Secrets, not in committed env files.

Required production variables:

- `ENVIRONMENT=prod`
- `DEBUG=false`
- `CORS_ORIGINS=https://app.flowabot.com`
- `MONGODB_URI=<mongodb atlas uri>`
- `DATABASE_NAME=<production db name>`
- `CHROMA_HOST=<cloudflare tunnel hostname>`
- `CHROMA_PORT=443`
- `CHROMA_SSL=true`
- `CHROMA_AUTH_TOKEN=<secret>`
- `CLOUDFLARE_ACCESS_CLIENT_ID=<service token client id>`
- `CLOUDFLARE_ACCESS_CLIENT_SECRET=<service token client secret>`
- `CHROMA_COLLECTION_NAME=document_chunks`
- `MODEL_PROVIDER=<openai|openrouter|mistral>`
- `MODEL_NAME=<production model>`
- `MODEL_API_KEY=<secret>`
- `EMBEDDING_PROVIDER=<openai|openrouter|mistral>`
- `EMBEDDING_MODEL=<embedding model>`
- `EMBEDDING_API_KEY=<optional secret>`
- `JWT_SECRET_KEY=<long random secret>`

Recommended additional controls:

- Use Cloudflare Access policies for Azure-to-Hetzner traffic.
- Restrict Hetzner firewall so Chroma is not publicly exposed.
- Rotate keys/tokens regularly and immediately after accidental exposure.

Production bootstrap commands and end-to-end setup steps were meant to live in
`docs/ops/production-bootstrap.md`, but **that file has never existed** — the
reference was already dangling before the monorepo migration. The closest thing
that does exist is [`docs/ops/live-execution-checklist.md`](docs/ops/live-execution-checklist.md).

## Code Formatting & Linting

This project uses **Ruff** for both linting and formatting Python code.

### VS Code Setup (Recommended)

1. Install the following extensions:
   - [Ruff]

2. **Open the monorepo root** (`EuroBot/`) in VS Code — not this `api/` folder.

   The root `.vscode/settings.json` configures the whole workspace. Formatters
   are language-scoped, which matters here: Ruff is bound to `[python]` only, so
   it will not try to format the TypeScript in `web/` and `landing-page/`.
   pytest is pointed at `api/tests` with its working directory set to `api/`,
   so test discovery works despite `pytest.ini` not being at the repo root.

   *(This replaces the old `PVP.code-workspace` multi-root setup, which existed
   only to stitch the separate frontend and backend repos together. In a
   monorepo, opening the root does the same job with no extra file.)*

3. After opening, code will **automatically format and fix imports on save** (Ctrl+S)

### Other Editors (PyCharm, IntelliJ, etc.)

1. Install the Ruff plugin (`Settings → Plugins → search Ruff`)
2. Enable **"Run on save"** in the Ruff plugin settings

### Pre-commit Hook

After cloning the repo, run this once to activate the hook:
```bash
pre-commit install
```

From then on, Ruff will automatically lint and format your staged files on every `git commit`.

### Manual Commands

Run these from the `api/` folder:

|               Command               |           Description            |
|-------------------------------------|----------------------------------|
| `ruff check app tests`              | Check for lint errors            |
| `ruff check app tests --fix`        | Auto-fix lint errors             |
| `ruff format app tests`             | Auto-fix formatting              |
| `ruff format app tests --check`     | Check formatting without changes |
