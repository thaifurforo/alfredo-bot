# Job `financas`

Deterministic finance panel from YAML config + card/Gmail sources + Splitwise CSV dedupe (Gmail readonly).

## Setup

1. Follow [docs/operations/financas.md](../../docs/operations/financas.md).
2. Put real amounts in the private config repo (see [docs/personalization.md](../../docs/personalization.md)).
3. Set `FINANCAS_PANEL_URL` to the Access-protected Pages URL.

## Guards

- Never mutates Gmail.
- Always writes `sites/financas/`.
