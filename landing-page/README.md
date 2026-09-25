# landing-page — EuroBot marketing site

Public marketing site for EuroBot, with a Supabase-backed waitlist form. Part
of the [EuroBot monorepo](../README.md).

Runs on **http://localhost:3001**.

## Why 3001

Both this app and `web/` are Next.js and both default to port 3000. `web/` keeps
3000 because `web/src/middleware.ts` routes by `Host` header and its admin panel
only resolves at `admin.localhost:3000` — moving it would break admin routing.
So the landing page moved instead. The port is set in `package.json`
(`next dev -p 3001`), not by an env var.

## Setup

```bash
cp .env.example .env.local   # then fill in the Supabase values
npm install
npm run dev
```

## Environment variables

| Variable | Purpose |
| --- | --- |
| `SUPABASE_URL` | Supabase project URL |
| `SUPABASE_ANON_KEY` | Supabase anon key |

Both are **server-side only** and deliberately not prefixed with
`NEXT_PUBLIC_`. They are read in `src/app/api/waitlist/route.ts`, which runs on
the server, so the key never reaches the browser. Do not add the prefix.

## Scripts

| Command | Description |
| --- | --- |
| `npm run dev` | Dev server on :3001 |
| `npm run build` | Production build |
| `npm run start` | Serve the production build on :3001 |
| `npm run lint` / `lint:fix` | ESLint |
| `npm run format` / `format:check` | Prettier |

There are **no tests** — no test runner is installed.

## Architecture notes

Mostly static: `src/components/landing/` renders the page, `src/components/ui/`
holds shared primitives. The only dynamic piece is
`src/app/api/waitlist/route.ts`, which inserts into a Supabase `waitlist` table
(`email`, `marketing_consent`) and treats Postgres error `23505` as "already
signed up".

**This app does not talk to the EuroBot API.** Supabase is a completely separate
datastore from the MongoDB used by `api/`. That split is inherited from when
this was its own repository; worth an explicit decision rather than assuming it
was designed that way.

Tailwind v4 — there is no `tailwind.config.js`. The theme lives in
`src/app/globals.css` under `@theme inline`, and its palette, fonts (Plus
Jakarta Sans, IBM Plex Mono) and `Button`/`Input` styling intentionally mirror
`web/`. If you restyle one, check the other. The Open Graph image is generated
by `src/app/opengraph-image.tsx`, not a static PNG.

**Marketing claims are compliance-relevant.** `DataPractices.tsx` and the
widget preview in `Hero.tsx` state what the product does with personal data.
Each claim is annotated with the code or infrastructure that backs it. Do not
add "GDPR compliant", "AI Act compliant", "certified" or "data never leaves the
EU" — none is backed (model inference goes to an external provider whose EU
residency is not yet confirmed; see `docs/compliance/openai-eu-residency.md`).
If a backing control changes — for example, masking or retention is turned off
— the copy must change with it.

The product name is EuroBot, but the domain is still `flowabot.com`. SEO assets
(`public/robots.txt`, `public/sitemap.xml`, and the metadata and JSON-LD in
`src/app/layout.tsx`) hardcode `https://flowabot.com`. `sitemap.xml` also has a
static `<lastmod>` that will silently go stale.
