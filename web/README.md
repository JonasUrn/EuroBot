# web — EuroBot main frontend

The main Next.js app: customer chat, the creator admin panel, and the source for
the embeddable chat widget. Part of the [EuroBot monorepo](../README.md) — see
the root README for the full stack and the [Makefile](../Makefile) for shortcuts.

Runs on **http://localhost:3000**. The admin panel is served on the separate
host `http://admin.localhost:3000` (see `src/middleware.ts`).

## Environment Variables

Copy `.env.example` to `.env.local`. The defaults work for local development:

```
NEXT_PUBLIC_API_URL=http://localhost:8000
NEXT_PUBLIC_ADMIN_HOST=admin.localhost
```

Run the development server using:

```bash
npm run dev
```

This will start the application on [http://localhost:3000](http://localhost:3000).

### Generating env variables

Both variables in `.env.local` are configuration, not secrets — but they each have setup steps so the creator-admin panel and customer app can coexist on the same dev box.

#### `NEXT_PUBLIC_API_URL`

The backend base URL. Defaults to `http://localhost:8000` which matches the backend's default port. Change only if you run the backend somewhere else.

Because the variable is `NEXT_PUBLIC_*`, Next.js bakes it into the client bundle at build time — **restart `npm run dev`** after changing it.

#### `NEXT_PUBLIC_ADMIN_HOST`

The hostname that serves the creator-admin panel. `src/middleware.ts` compares the incoming request's `Host` header against this value:

- On the admin host, only `/admin/*` responds; everything else returns 404.
- On the customer host, `/admin/*` returns 404; everything else responds.

**Dev value:** `admin.localhost`

Modern Windows, macOS, and Linux resolve `*.localhost` to `127.0.0.1` automatically. Verify:

```bash
ping admin.localhost
```

If that doesn't resolve (older Windows, some corporate DNS), add this line to `C:\Windows\System32\drivers\etc\hosts` (as administrator) or `/etc/hosts` on macOS/Linux:

```
127.0.0.1    admin.localhost
```

Then visit `http://admin.localhost:3000/admin/login` to reach the admin panel, and `http://localhost:3000` for the customer app.

**Prod value:** `admin.flowabot.com`

You'll also need a DNS A/CNAME record for `admin.flowabot.com` pointing at the same server as `app.flowabot.com`, and to extend your TLS cert to cover the subdomain (Let's Encrypt: add it to the SAN list; Vercel/Netlify: add as a project domain).

Because this is `NEXT_PUBLIC_*`, rebuild after changing.

#### Backend CORS

When running the admin panel locally, add the admin host to the backend's `CORS_ORIGINS`:

```
CORS_ORIGINS=http://localhost:3000,http://127.0.0.1:3000,http://admin.localhost:3000
```

## Installation & Dependencies

After pulling new changes, if you see module resolution errors related to markdown components, run:

```bash
npm install remark-gfm
```

This package enables GitHub Flavored Markdown (GFM) support in React Markdown components.

## Code Formatting & Linting

This project uses **ESLint** and **Prettier** to enforce code quality and consistent formatting.

### VS Code Setup

1. Install the following extensions:
   - [ESLint]
   - [Prettier - Code formatter]

2. **Open the monorepo root** (`EuroBot/`) in VS Code — not this `web/` folder.

   The root `.vscode/settings.json` configures the whole workspace and is
   already set up for the mix of languages: Prettier is bound to TS/JS/CSS/JSON,
   Ruff to Python, ESLint is scoped to `web/` and `landing-page/`, and pytest is
   pointed at `api/tests`.

   *(This replaces the old `PVP.code-workspace` multi-root setup, which existed
   only to stitch the separate frontend and backend repos together. In a
   monorepo, opening the root does the same job with no extra file.)*

3. After opening, code will **automatically format on save** (Ctrl+S)

### Other Editors (IntelliJ, WebStorm, etc.)

1. Install the Prettier plugin (`Settings → Plugins → search Prettier`)
2. Enable **"Run on save"** in `Settings → Languages & Frameworks → Prettier`
3. ESLint should be detected automatically from `eslint.config.mjs`

### Manual Commands

Run these from the `web/` folder:

| Command                | Description                             |
| ---------------------- | --------------------------------------- |
| `npm run lint`         | Check for lint errors                   |
| `npm run format:check` | Check formatting without making changes |
| `npm run format`       | Auto-fix all formatting issues          |

## Testing the Widget

The embeddable chat widget is built as a standalone JS bundle (`public/widget.js`) that any website can load via a `<script>` tag.

### Build the widget

```bash
npm run build:widget
```

Output: `public/widget.js` (~466 kB, ~135 kB gzipped).

Run this after any change to files under `src/widget/`.

### Open the test page

With the dev server running (`npm run dev`) and the backend up (`docker-compose up`), open:

```
http://localhost:3000/test-widget.html
```

The page embeds the widget pointed at `http://localhost:8000` using enterprise ID `69dbe09eb5a2c6fb7bf5c67f`. To test a different enterprise, edit the `ENTERPRISE_ID` constant at the top of `public/test-widget.html`.

### Test checklist

The page includes an 8-item checklist. Run through it manually after any widget change:

| #   | What to check                        | How                                                                                                                  |
| --- | ------------------------------------ | -------------------------------------------------------------------------------------------------------------------- |
| 1   | **Anonymous auth**                   | DevTools → Application → Local Storage → `flowabot_widget_token`. Decode at jwt.io — role should be `anonymous`.     |
| 2   | **Bot streaming response**           | Send any message. Reply should stream in word-by-word with no network error.                                         |
| 3   | **Chat history persists on refresh** | Send a message, hard-refresh (Ctrl+Shift+R). Same conversation reloads — no new anonymous user created.              |
| 4   | **New Chat — no double creation**    | Click "New Chat". Only ONE `POST /conversations` should appear in the Network tab.                                   |
| 5   | **No WebSocket reconnect spam**      | Open Console. After load, no repeated "WebSocket connection closed before established" errors.                       |
| 6   | **Employee handoff**                 | Send "I want a refund". Accept handoff modal. Reply from admin panel → Tickets should appear in widget in real time. |
| 7   | **CSS isolation**                    | The red test text on the page must NOT appear inside the widget (Shadow DOM).                                        |
| 8   | **Rate limiter**                     | Open a private window, refresh 11+ times within 60 s — the 11th anonymous user creation should return HTTP 429.      |

### Token isolation note

The widget stores its JWT under the key `flowabot_widget_token`, separate from the admin panel's `access_token`. This prevents a logged-in admin on the same `localhost` origin from having their token picked up by the widget (which would result in 403s, since the widget endpoint blocks non-anonymous roles).

## Testing Customer Registration

Customers are not tied to a single company — they can chat with multiple organisations. To test the full flow:

1. Go to `http://localhost:3000/register` and create a company account. After registering you will land at `/{enterprise_id}/admin` — copy the `enterprise_id` from the URL.
2. Open a new private/incognito window and navigate to `http://localhost:3000/?org_id=<enterprise_id>`. This simulates a customer arriving via a company-shared link.
3. Register or log in as a customer — you will be redirected to `/chat` with a conversation for that company already open.
4. To start a chat with a different company manually, click **New Chat** in the sidebar and select a company from the dropdown.
