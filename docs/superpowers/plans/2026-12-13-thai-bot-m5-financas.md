# Thai-bot M5 Finanças (config + painel + Nubank) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Job determinístico `financas` que carrega config YAML (renda/fixas/caixinhas/regras Marcos), ingere **uma** fonte (fatura Nubank via Gmail readonly ou fixture), gera o painel único “Minhas finanças” (mês atual + previsão do próximo) e publica em Cloudflare Pages sob Access; dúvidas → `exceptions/`.

**Architecture:** Config versionada em YAML. Parser Nubank puro (texto de e-mail/CSV sintético). Agregação determinística (sem LLM). HTML em `sites/financas/` reutilizado em todo deploy (um painel só). Cron dia 1 ~09:00 BRT + `workflow_dispatch`. Telegram: resumo + link + contagem de dúvidas.

**Tech Stack:** Python 3.12+, PyYAML, Gmail readonly helpers existentes, pytest, Wrangler Pages (mesmo padrão do email-summary).

**Spec:** [docs/superpowers/specs/2026-03-12-thai-bot-design.md](../specs/2026-03-12-thai-bot-design.md) §5.3 — marco **M5**.

## Global Constraints

- Gmail **somente leitura** neste job (nunca label/archive/trash/send/mark-read).
- Sem LLM pública; sem custo extra.
- Um único painel finanças (`sites/financas`); nunca criar segundo site de finanças.
- Fora de escopo M5: Itaú, Amazon Bradescard, Mercado Pago, Splitwise, OFX multi-banco, revisão Ollama.
- Telegram: PT-BR curto; gate `TELEGRAM_CHAT_ID`; link Access-protegido (`FINANCAS_PANEL_URL`).
- Não editar `.cursor/plans/`.
- Valores reais de salário/senhas só via secrets/env local — YAML pode ter placeholders documentados.

**Fixed / defaults:**
- Nubank fatura from hint: `nubank` / `fatura`
- Lookback Gmail: 45 days
- Cartão adicional Marcos final `5607` → não conta como consumo dela
- Rateio 50/50 só quando regra YAML marca `split_with_marcos: true` (M5: aplicar na agregação se merchant bater pattern)

---

## File map (M5)

| Path | Responsibility |
|------|----------------|
| `config/financas.yaml` | Renda, fixas, caixinhas, regras Marcos, patterns Nubank |
| `src/thai_bot/financas_config.py` | Load + validate YAML → dataclasses |
| `src/thai_bot/nubank_fatura.py` | Parse fatura text/CSV → `Transaction` list |
| `src/thai_bot/financas_panel.py` | Aggregate month + forecast; render HTML; write state |
| `jobs/financas/run.py` | Job entrypoint |
| `jobs/financas/README.md` | Setup |
| `sites/financas/index.html` | Generated panel (committed like email-summary) |
| `data/financas/state.json` | Last run snapshot (non-secret) |
| `data/financas/exceptions/.gitkeep` | Outliers / dúvidas |
| `.github/workflows/financas.yml` | Cron day 1 12:00 UTC + dispatch + CF deploy |
| `docs/setup-m5-financas.md` | Access project + secrets |
| `fixtures/financas/nubank_fatura_sample.txt` | Synthetic fatura |
| `tests/test_financas_config.py` | Config load |
| `tests/test_nubank_fatura.py` | Parser |
| `tests/test_financas_panel.py` | Aggregation + HTML |
| `tests/test_financas_job.py` | E2E fakes via importlib |
| `.env.example` / `README.md` | `FINANCAS_PANEL_URL` |

---

### Task 1: Finanças config loader

**Files:**
- Create: `config/financas.yaml`
- Create: `src/thai_bot/financas_config.py`
- Create: `tests/test_financas_config.py`

**Interfaces:**
- `load_financas_config(path: Path | None = None) -> FinancasConfig`
- Dataclasses: `Income`, `FixedExpense`, `Caixinha`, `MarcosRules`, `FinancasConfig`
- Fields from YAML: `income.salary_liquido`, `income.decimo_terceiro`, `income.bonus_marco`, `fixed_expenses[]` (`name`, `amount`, `cadence`, `split_with_marcos`, `starts_on` optional), `caixinhas[]` (`name`, `monthly_amount`, `rule`), `marcos.nubank_card_last4_ignore: "5607"`, `marcos.default_split_ratio: 0.5`, `nubank.gmail_query`, `nubank.lookback_days`

- [ ] **Step 1: Failing test** — load sample YAML, assert salary and one fixed expense

- [ ] **Step 2: Implement YAML + loader**

- [ ] **Step 3: pytest pass; commit**

```bash
git commit -m "feat: add financas YAML config loader"
```

---

### Task 2: Nubank fatura parser

**Files:**
- Create: `src/thai_bot/nubank_fatura.py`
- Create: `fixtures/financas/nubank_fatura_sample.txt`
- Create: `tests/test_nubank_fatura.py`

**Interfaces:**
- `@dataclass(frozen=True) class Transaction: date: date; description: str; amount: float; card_last4: str | None`
  - `amount` negativo = gasto; positivo = pagamento/crédito (convenção explícita no módulo)
- `parse_nubank_fatura_text(text: str) -> list[Transaction]`
  - Aceitar linhas `DD MMM  descrição  - R$ 12,34` e CSV `date,title,amount` (ISO date, amount float)
- `filter_ignored_card(txs, last4: str) -> list[Transaction]` — drop txs cujo `card_last4 == last4`
- Fixture com ≥3 gastos + 1 linha cartão 5607

- [ ] **Step 1–4: TDD; commit**

```bash
git commit -m "feat: parse Nubank fatura text into transactions"
```

---

### Task 3: Panel aggregation + HTML

**Files:**
- Create: `src/thai_bot/financas_panel.py`
- Create: `tests/test_financas_panel.py`
- Create: `sites/financas/index.html` (stub then overwritten by job)
- Create: `data/financas/state.json` initial `{"month": null, "updated_at": null}`
- Create: `data/financas/exceptions/.gitkeep`

**Interfaces:**
- `build_month_snapshot(config, transactions, *, year: int, month: int) -> dict`
  - Keys: `year`, `month`, `income_total`, `fixed_total`, `variable_total`, `caixinhas_total`, `gastos` (list), `renda` (list), `caixinhas` (list), `previsao_proximo` (dict with same totals from config only + recurring), `duvidas` (list of exception dicts)
- Variable gastos = sum of abs(negative txs) after ignoring Marcos card; mark `split_with_marcos` if description matches any fixed expense name casefold or config `split_patterns`
- Unknown / zero-amount / parse-odd → append to `duvidas`
- `render_financas_html(snapshot: dict) -> str` — título “Minhas finanças: gastos, renda e caixinhas”; seções real do mês + previsão; lista numerada de dúvidas
- `write_panel(snapshot, html_path, state_path, exceptions_dir) -> None`

- [ ] **Step 1–4: TDD; commit**

```bash
git commit -m "feat: build financas month snapshot and HTML panel"
```

---

### Task 4: Financas job

**Files:**
- Create: `jobs/financas/run.py`
- Create: `jobs/financas/README.md`
- Create: `tests/test_financas_job.py`

**Interfaces:**
- `run(ctx: JobContext) -> JobResult`
- Inject `gmail` fake or live; `fatura_text` override for tests
- Live: `search_messages(config.nubank.gmail_query)` + body/snippet concat; parse; if no messages and no override → ok with summary “0 faturas” and panel still rendered from config-only forecast
- Write panel under repo `sites/financas/index.html` and `data/financas/`
- Telegram via existing notify if `TELEGRAM_CHAT_ID` set: `financas: {month} · gastos R$ X · {n} dúvidas · {url}`
- Hard comment: Gmail readonly
- Load job via importlib in tests (avoid `run` module collision)

- [ ] **Step 1–4: TDD; commit**

```bash
git commit -m "feat: add financas job with Nubank source and panel write"
```

---

### Task 5: Actions + docs + env

**Files:**
- Create: `.github/workflows/financas.yml`
- Create: `docs/setup-m5-financas.md`
- Modify: `.env.example`, `README.md`
- Optional: second wrangler note — deploy `sites/financas` with `--project-name=thai-bot-financas` (não alterar `wrangler.toml` do email; documentar CLI flag)

**Workflow:**
- Cron `0 12 1 * *` (09:00 BRT) + dispatch
- Same Python/token pattern as terapia/email
- Deploy Pages if Cloudflare secrets set
- Commit back `sites/financas/index.html` + `data/financas/state.json` when changed (contents: write)

- [ ] **Step 1: Implement workflow + docs**

- [ ] **Step 2: Full pytest; commit**

```bash
git commit -m "ci: add financas workflow and panel setup docs"
```

---

### Task 6: Verification

- [ ] `pytest` full suite green
- [ ] Manual checklist in PR: Access app for `thai-bot-financas.pages.dev` + wildcard before first deploy; set `FINANCAS_PANEL_URL`
- [ ] Open PR

---

## Out of scope (later milestones)

Itaú, Bradescard (PDF password), Mercado Pago, Splitwise export, Ollama exception review, multi-source merge, day-last-of-month conferência cron.

**M6+:** remaining sources + local exception loop.
