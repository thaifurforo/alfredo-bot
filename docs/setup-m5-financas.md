# Setup M5 — Finanças (painel + Nubank)

## 1. Config

Edit [config/financas.yaml](../config/financas.yaml): salário, fixas, caixinhas, query Gmail Nubank. Amounts are non-secret structure; tune to real values locally before relying on the panel.

**Cartões compartilhados (não ignore):** `marcos.split_card_last4` (ex. `5607`) e `marcos.split_card_tags` (ex. `thaicos`). Toda compra nesses cartões é 50/50: sua metade entra em gastos; a do Marcos em **a receber** (você paga a fatura inteira). Merchants 50/50 no cartão principal usam `split_patterns`. Deduplicar com Splitwise é M6.

## 2. Gmail readonly

The financas job only searches and reads message bodies. Reuse the existing Google token (gmail.modify already includes read). Query default:

`from:nubank subject:fatura newer_than:45d`

Synthetic fixture for local tests: [fixtures/financas/nubank_fatura_sample.txt](../fixtures/financas/nubank_fatura_sample.txt).

## 3. Cloudflare Pages project (one finance panel)

Create / deploy project name **`thai-bot-financas`** (Direct Upload). Do **not** change [wrangler.toml](../wrangler.toml) (that file stays on email-summary). The workflow deploys with:

```bash
npx --yes wrangler@4.173.1 pages deploy sites/financas --project-name=thai-bot-financas
```

Before the first deploy, put Cloudflare Access on:

- `thai-bot-financas.pages.dev`
- `*.thai-bot-financas.pages.dev`

Same allowlist email as the email summary site. Never leave the panel public.

## 4. GitHub secrets

| Secret | Required | Notes |
|--------|----------|-------|
| `GOOGLE_TOKEN_JSON` | yes (for live Gmail) | Same as email/terapia |
| `FINANCAS_PANEL_URL` | yes (Telegram link) | Access-protected URL |
| `TELEGRAM_BOT_TOKEN` / `TELEGRAM_CHAT_ID` | for notify | |
| `CLOUDFLARE_API_TOKEN` / `CLOUDFLARE_ACCOUNT_ID` | for deploy | Same as email |

## 5. Workflow

[`.github/workflows/financas.yml`](../.github/workflows/financas.yml): cron day 1 12:00 UTC (~09:00 BRT) + `workflow_dispatch`. Commits updated `sites/financas/index.html` and `data/financas/state.json` when changed.

## Out of scope here

Itaú, Bradescard PDF password, Mercado Pago, Splitwise, Ollama review — later milestones.
