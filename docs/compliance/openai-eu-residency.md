# OpenAI EU data residency + zero retention — setup runbook

**Task:** F1 (EU-hosted inference migration)
**Owner:** _(fill in — whoever administers the OpenAI organisation)_
**Status:** _(not started / done on YYYY-MM-DD)_

---

## Why this is a document and not a code change

F1 was originally scoped as a provider migration. It is not one.

OpenAI offers EU data residency as an **organisation setting**, so the
sovereignty requirement is met by configuring the account rather than by
switching providers. That means:

- No change to `MODEL_PROVIDER` / `EMBEDDING_PROVIDER` (both stay `openai`).
- `text-embedding-3-small` stays, so **no re-embedding migration** — existing
  vectors in the `document_chunks` Chroma collection remain valid and
  queryable. Moving to Mistral would have changed the embedding dimensionality
  (1024 vs 1536) and required re-indexing every document.
- Cost: €0.

The alternative — Mistral — has a stronger sovereignty story (EU company, not
just EU processing location). If that becomes a commercial requirement, the
code already supports it: `mistral` is in `PROVIDER_REGISTRY`
(`api/app/api/infrastructure/llm/registry.py`). The work would be the re-embed,
not the routing.

**What this setting carries legally:** the DPA plus EU processing location is
what makes the transfer lawful under GDPR Ch. V / Art. 28. The PII masking
shipped in Task C1 is the data-minimisation measure layered on top — it reduces
what crosses the boundary, it does not make crossing it lawful. Both are needed.

---

## Steps

### 1. Confirm which OpenAI organisation is in use

The API key in `MODEL_API_KEY` belongs to one organisation. Residency is set per
organisation, so setting it on the wrong one changes nothing.

1. Sign in at <https://platform.openai.com>.
2. **Settings → General** — note the **Organization ID** (`org-…`).
3. **Settings → API keys** — confirm the key currently in production belongs to
   this org. If several orgs exist, this is the most common way the setting
   silently fails to apply.

Record the org ID here: `________________`

### 2. Enable EU data residency

> Residency must be set **before** the traffic you want covered. It is not
> retroactive — data already processed in the US stays processed in the US.

1. **Settings → Data controls** (on some plans: **Settings → General → Data
   residency**).
2. Set region to **Europe / EU**.
3. If the option is absent, it is gated by plan or requires Sales — open a
   support request from **Help → Contact support** asking to enable EU data
   residency for org `org-…`. This can take a few business days; note the
   ticket ID here: `________________`

### 3. Enable zero data retention

1. **Settings → Data controls**.
2. Confirm **"Improve the model for everyone"** is **off**. API traffic is
   excluded from training by default, but confirm it explicitly and screenshot
   it.
3. Request **Zero Data Retention (ZDR)** for the org. On most plans this is not
   self-service — raise it in the same support request as step 2.

Without ZDR, OpenAI retains API inputs and outputs for up to 30 days for abuse
monitoring. That is a defensible retention basis, but it must be **disclosed in
the privacy policy and recorded in the ROPA** if it applies. Do not claim ZDR in
the privacy policy until it is confirmed in writing.

ZDR confirmed: ☐ yes ☐ no — if no, retention window is **30 days** and the
privacy policy must say so.

### 4. Sign and file the DPA

1. Go to <https://openai.com/policies/data-processing-addendum>.
2. Complete it for the legal entity that operates EuroBot (not a personal
   account).
3. Save the countersigned PDF alongside the other processor agreements.
4. Note the date and the entity name in the ROPA.

The DPA incorporates the SCCs, which is what covers any residual transfer.

### 5. Verify it actually took effect

Configuration that was never verified is not a control.

1. In **Settings → Data controls**, confirm the region reads Europe/EU.
2. Send one real request through the deployed API and confirm it still
   succeeds — residency changes the serving region and occasionally the
   available model list.
3. Confirm `MODEL_NAME` is still available in the EU region. If the configured
   model is not offered there, requests fail with a model-not-found error.
   Check the current value in `api/app/config.py` (`model_name`).
4. Screenshot the residency and retention settings and file them with the DPA.
   This screenshot is the evidence a DPIA or an auditor will ask for.

### 6. Record it

Update, in this order:

- **ROPA (Art. 30)** — processor: OpenAI; purpose: inference + embeddings;
  location: EU; retention: ZDR or 30 days; safeguard: DPA + SCCs.
- **Privacy policy** — the provider, the processing location and the retention
  window must match what was actually confirmed above.
- `docs/compliance/jira-tasks.md` — mark F1 done, with the org ID and date.

---

## What is enforced in code

`MODEL_PROVIDER=openrouter` and `EMBEDDING_PROVIDER=openrouter` are **rejected at
startup when `ENVIRONMENT=production`** — see `validate_eu_providers()` in
`api/app/config.py`. OpenRouter brokers to arbitrary upstream hosts worldwide, so
no EU guarantee survives it. It stays available in development because it is
useful for testing against cheap models.

There is deliberately **no `EU_SOVEREIGN_MODE` flag**, despite Task A3 listing
one. Sovereignty is not a mode to switch on: Groq and Google are already gone
from the provider registry, and the one remaining non-EU path is blocked in
production by the check above. A flag would only create a supported way to turn
the guarantee off.

**This code check does not verify residency.** It constrains which provider is
called; whether that provider serves from the EU is what the steps above
establish. Both halves are required.
