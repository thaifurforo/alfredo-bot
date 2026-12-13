# Setup M6 — Demais faturas + Splitwise + crons

Builds on [setup-m5-financas.md](setup-m5-financas.md). Same panel: `sites/financas`.

## Fontes

| Fonte | Como entra | Config |
|-------|------------|--------|
| Nubank | Gmail readonly (já M5) | `nubank.gmail_query` |
| Itaú | Gmail body text | `itau.gmail_query` |
| Amazon Bradescard | PDF anexo no Gmail (prioridade) ou corpo do e-mail; senha só em secret | `bradescard.*` + `BRADESCARD_PDF_PASSWORD` |
| Mercado Pago / ML | Gmail body | `mercado_pago.gmail_query` |
| Splitwise | CSV export em `data/financas/splitwise_export.csv` | `splitwise.*` |

Coloque o CSV do Splitwise (export) no path configurado antes do cron, ou faça commit do arquivo atualizado. Itens 50/50 já no Splitwise **reduzem** “a receber do Marcos” (dedupe por data±2d + valor).

## Secrets novos

| Secret | Uso |
|--------|-----|
| `BRADESCARD_PDF_PASSWORD` | Descriptografar PDF Bradescard. Nunca logar / nunca Telegram. |

## Crons

- Dia **1**, 12:00 UTC (~09:00 BRT): `mode=fechamento`
- Dias **28–31**, 11:00 UTC (~08:00 BRT): `mode=conferencia` só se for o **último** dia do mês

`workflow_dispatch` aceita input `mode`.

## Fixtures

Ver `fixtures/financas/` para formatos sintéticos de cada parser.
