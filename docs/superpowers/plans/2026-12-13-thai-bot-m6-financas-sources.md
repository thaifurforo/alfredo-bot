# Thai-bot M6 Finanças fontes + Splitwise + crons Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Estender o job `financas` com Itaú, Amazon Bradescard (PDF senha), Mercado Pago, import Splitwise (export CSV) com dedupe do “a receber”, e cron extra no último dia do mês — atualizando o **mesmo** painel `sites/financas`.

**Architecture:** Parsers por fonte → `Transaction` com `source`. Job agrega todas as fontes + Splitwise. Snapshot/painel já existentes. Dois schedules no workflow (dia 1 e último dia) via cron + `mode` no contexto.

**Tech Stack:** Python 3.12+, pypdf (Bradescard), PyYAML, Gmail readonly, pytest.

**Spec:** §5.3 / M6 — [2026-03-12-thai-bot-design.md](../specs/2026-03-12-thai-bot-design.md).

## Global Constraints

- Gmail readonly; nunca vazar senha Bradescard em logs/Telegram.
- Um painel só (`sites/financas`).
- Sem LLM pública.
- Não implementar M7 (fila Ollama / skill Cursor).
- Não editar `.cursor/plans/`.

---

## File map

| Path | Responsibility |
|------|----------------|
| `src/thai_bot/nubank_fatura.py` | Add optional `source` on Transaction (default nubank) |
| `src/thai_bot/itau_fatura.py` | Parse Itaú text/CSV → Transaction |
| `src/thai_bot/bradescard.py` | Unlock PDF + parse line items; password from env |
| `src/thai_bot/mercado_pago.py` | Parse MP / ML order email text |
| `src/thai_bot/splitwise_import.py` | Parse Splitwise CSV; dedupe vs marcos shares |
| `src/thai_bot/financas_sources.py` | Collect txs from all sources for a run |
| `src/thai_bot/financas_config.py` / `config/financas.yaml` | Queries per source |
| `src/thai_bot/financas_panel.py` | Show sources; apply Splitwise dedupe on a_receber |
| `jobs/financas/run.py` | Wire sources + mode |
| `.github/workflows/financas.yml` | Add last-day cron; pass mode |
| `docs/setup-m6-financas-sources.md` | Secrets / fixtures |
| `fixtures/financas/*` | Synthetic samples |
| `tests/test_*` | Per module + job |

---

### Task 1: Transaction source + Itaú parser

- Extend `Transaction` with `source: str = "nubank"`
- `parse_itau_fatura_text` similar line/CSV formats
- Fixtures + tests; commit

### Task 2: Bradescard PDF

- `decrypt_pdf(data, password) -> str` text; fail → exception dict without password
- `parse_bradescard_text(text) -> list[Transaction]` source=`bradescard`
- Env `BRADESCARD_PDF_PASSWORD`; never log password
- Fixture: unencrypted sample text (tests skip real encrypt or use pypdf to encrypt in test)
- Add `pypdf` dependency

### Task 3: Mercado Pago

- `parse_mercado_pago_text` → txs source=`mercado_pago`
- Fixture + tests

### Task 4: Splitwise import + dedupe

- `parse_splitwise_csv` → expenses with `cost`, `date`, `description`, `marcos_owed`
- `apply_splitwise_dedupe(snapshot, expenses) -> snapshot` reduces `a_receber_marcos` for matched items; marks `covered_by_splitwise` on gastos; leftover Splitwise balance in snapshot
- Match: date ±2d and amount ≈ marcos_share (0.02) or full amount/2

### Task 5: Source collector + job + panel + crons

- `collect_financas_transactions(ctx, cfg) -> list[Transaction]`
- Config keys: `itau.gmail_query`, `bradescard.gmail_query`, `mercado_pago.gmail_query`, `splitwise.export_path` (local/Actions artifact path)
- Job mode: `fechamento` (default) | `conferencia` (last day — still rebuilds panel; summary tag)
- Workflow: cron day 1 + cron `0 11 28-31 * *` with shell check last day OR two jobs; simplest: second schedule `0 11 28-31 * *` and Python skips if not last day of month
- Docs + `.env.example` `BRADESCARD_PDF_PASSWORD`
- Full pytest; PR

---

**Out of scope:** Ollama exception loop (M7), OCR Splitwise screenshots, live bank APIs.
