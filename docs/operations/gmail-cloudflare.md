# Gmail OAuth and Cloudflare Access

## Google

1. Desktop OAuth client with Gmail (readonly for terapia/financas; modify for the email job) and Drive if you use terapia.
2. Store the refresh token as `GOOGLE_TOKEN_JSON` (secret) or `GOOGLE_TOKEN_FILE`.
3. `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET` override values inside the JSON when needed.

## Cloudflare

Host panels (`sites/email-summary`, `sites/financas`) on **Pages**, not GitHub Pages.

Create Access policies **before** the first public deploy. Example project names: `alfredo-email-summary`, `alfredo-financas`. Allowlist your email.

Wrangler example: `wrangler.toml` in the repo root (email summary). Duplicate the pattern for finances.

Secrets used by workflows (set on public **`thaifurforo/alfredo-bot`**): `CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ACCOUNT_ID`, `EMAIL_SUMMARY_URL`, `FINANCAS_PANEL_URL`.
