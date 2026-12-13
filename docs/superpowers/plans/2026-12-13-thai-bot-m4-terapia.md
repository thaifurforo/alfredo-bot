# Thai-bot M4 Terapia + Drive Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Job determinístico `terapia` que encontra e-mails Contabilizei no Gmail, baixa PDF oficial da NFS-e (URL `notaprintpdf.aspx`), organiza em Google Drive `Thainara/AAAA/MM`, valida R$ 150/sessão, e notifica Telegram só se salvou algo ou erro.

**Architecture:** Reusar OAuth Google (estender scopes/Drive). Parsing puro de HTML/PDF texto + URL rewrite. Drive client cria pastas e faz upload sem sobrescrever. Cron Actions no dia 1 ~09:00 BRT. Sem LLM.

**Tech Stack:** Python 3.12+, google-api-python-client (Drive + Gmail), httpx for PDF download, optional pypdf for text extract, pytest.

**Spec:** [docs/superpowers/specs/2026-03-12-thai-bot-design.md](../specs/2026-03-12-thai-bot-design.md) §5.2 — marco **M4**.

## Global Constraints

- Gmail **somente leitura** neste job (nunca label/archive/trash/send/mark-read).
- Drive: nunca apagar nem sobrescrever; se arquivo existe, pular e avisar.
- Só terapia (BetaPsico / Henrique); não salvar ML/outros.
- Sem LLM pública; sem custo extra.
- Telegram: notificar só se salvou ou erro; PT-BR curto; gate `TELEGRAM_CHAT_ID`.
- Não implementar finanças neste marco.
- Não editar `.cursor/plans/`.

**Fixed config (YAML / env):**
- Contabilizei from: `naoresponda@contabilizei.com.br`
- Drive root folder id: env `DRIVE_TERAPIA_ROOT_ID` (folder “Thainara”)
- Session price: R$ 150
- Lookback: 60 days

---

## File map (M4)

| Path | Responsibility |
|------|----------------|
| `config/terapia.yaml` | Non-secret defaults (from, price, lookback, naming) |
| `src/thai_bot/nfse.py` | Rewrite print→pdf URL; parse atendimento dates; validate amount |
| `src/thai_bot/drive_client.py` | Ensure year/month folders; upload if missing; list by name |
| `src/thai_bot/gmail_client.py` | Add readonly search helpers (or separate `gmail_readonly.py`) |
| `jobs/terapia/run.py` | Job entrypoint |
| `jobs/terapia/README.md` | Setup |
| `.github/workflows/terapia.yml` | Cron day 1 12:00 UTC (~09:00 BRT) + dispatch |
| `docs/setup-m4-terapia-drive.md` | OAuth scopes Drive + folder id |
| `tests/test_nfse.py` | URL + date parsing + validation |
| `tests/test_drive_client.py` | Fake drive |
| `tests/test_terapia_job.py` | End-to-end with fakes |
| `.env.example` | `DRIVE_TERAPIA_ROOT_ID`, note scopes |

---

### Task 1: NFS-e URL rewrite + date/amount parsing

**Files:**
- Create: `src/thai_bot/nfse.py`
- Create: `tests/test_nfse.py`

**Interfaces:**
- `to_pdf_url(html_print_url: str) -> str` — replace `notaprint.aspx` → `notaprintpdf.aspx` keeping query params `inscricao`, `nf`, `verificacao`
- `parse_atendimento_competencias(text: str) -> list[tuple[int,int]]` — extract session months `(year, month)` from “Datas dos atendimentos” (support multiple months)
- `session_count_from_amount(amount_reais: float, price: float = 150.0) -> int | None` — amount/price if divisible else None
- `validate_amount(amount_reais: float, expected_sessions: int | None, price: float = 150.0) -> bool`

Fixtures: synthetic HTML/snippet strings (no real NF).

- [ ] **Step 1: Failing tests** for URL rewrite and multi-month dates

- [ ] **Step 2: Implement**

- [ ] **Step 3: pytest pass; commit**

```bash
git commit -m "feat: add NFS-e URL rewrite and atendimento date parsing"
```

---

### Task 2: Drive client (no overwrite)

**Files:**
- Create: `src/thai_bot/drive_client.py`
- Create: `tests/test_drive_client.py`
- Modify: `pyproject.toml` if needed (same google libs)

**Interfaces:**
- Env/credentials: reuse `GOOGLE_TOKEN_JSON` / file; scopes must include `https://www.googleapis.com/auth/drive.file` (or drive) **in addition to** gmail — document re-consent.
- `build_drive_service()`
- `ensure_folder(service, parent_id: str, name: str) -> str` — find by name under parent or create
- `ensure_year_month(service, root_id: str, year: int, month: int) -> str` — `AAAA` then `MM`
- `file_exists(service, parent_id: str, name: str) -> bool`
- `upload_bytes(service, parent_id: str, name: str, data: bytes, mime: str) -> str | None` — if exists, return None and do not overwrite; else upload and return file id

Fake Drive for tests (in-memory tree).

- [ ] **Step 1–4: TDD; commit**

```bash
git commit -m "feat: add Drive client that never overwrites files"
```

---

### Task 3: Gmail readonly search for Contabilizei

**Files:**
- Modify: `src/thai_bot/gmail_client.py` (add helpers) OR create `src/thai_bot/gmail_readonly.py`
- Modify: `tests/test_gmail_client.py`

**Interfaces:**
- `search_messages(service, query: str, max_total: int = 50) -> list[EmailMessageView]` with body/snippet enough to find links — for terapia need HTML body or `format=full` / `format=raw` for matching messages only.
- Prefer: `get_message_body_html(service, msg_id) -> str` used only by terapia job.
- Query default: `from:naoresponda@contabilizei.com.br newer_than:60d`
- **Hard guard:** these helpers must not call modify/trash/send.

- [ ] **Step 1–4: TDD with fixture payloads; commit**

```bash
git commit -m "feat: add Gmail search and body fetch for readonly terapia job"
```

---

### Task 4: Job `terapia` run()

**Files:**
- Create: `config/terapia.yaml`
- Create: `jobs/terapia/run.py`
- Create: `jobs/terapia/README.md`
- Create: `tests/test_terapia_job.py`

**Behavior:**
1. Load config + env root id
2. Search Contabilizei messages (lookback 60d)
3. For each: extract prefeitura link → `to_pdf_url` → download PDF bytes (httpx; injectable downloader)
4. Parse text for atendimento dates + amount (injectable extractor; fixture PDFs as text)
5. For each competência month: ensure folder; upload `Thainara AAAA-MM.pdf` if missing
6. Track saved / skipped / errors; validate amount vs R$150
7. Comprovante matching: **MVP defer** automated Pix matching unless trivial — document that comprovantes dropped in Drive root named `Compartilhar comprovante*` can be handled in a follow-up; optional stub function `match_comprovante` returning None in M4
8. Return `JobResult` with summary; `exceptions` for failures

Inject `gmail`, `drive`, `download` via `ctx.config` for tests.

- [ ] **Step 1: Failing integration test** with fakes (one NF → two months → two uploads; existing file → skip)

- [ ] **Step 2: Implement**

- [ ] **Step 3: pytest; commit**

```bash
git commit -m "feat: add terapia job to file NFS-e PDFs on Drive"
```

---

### Task 5: Actions workflow + Telegram notify + docs

**Files:**
- Create: `.github/workflows/terapia.yml`
- Create: `docs/setup-m4-terapia-drive.md`
- Modify: `.env.example`, `README.md`
- Optional: `/terapia` dry-run command in telegram_app (nice-to-have; include if small)

**Workflow:**
- Cron `0 12 1 * *` (09:00 BRT) + `workflow_dispatch`
- Write token, run job with `dry_run=False`
- Notify Telegram **only if** saved>0 or not ok (use notify helper); failure step always alerts
- Secrets: existing Google + Telegram + `DRIVE_TERAPIA_ROOT_ID`

Docs: re-auth OAuth with Drive scope; how to copy folder id; Gmail readonly for this job.

- [ ] **Step 1–3: Add workflow/docs; commit**

```bash
git commit -m "ci: add terapia workflow and Drive setup docs"
```

---

### Task 6: M4 verification

- [ ] Full pytest pass
- [ ] No financas job yet
- [ ] Job never calls archive/trash/mark_read
- [ ] README links M4 setup
- [ ] Commit doc tweaks if needed

---

## Plan self-review

| Spec M4 item | Task |
|--------------|------|
| Contabilizei → PDF URL | 1, 3–4 |
| Drive Thainara/AAAA/MM | 2, 4 |
| No overwrite/delete | 2, 4 |
| R$150 validation | 1, 4 |
| Cron day 1 + notify if saved/error | 5 |
| Gmail readonly | 3–4 |
| Comprovante auto-match | Deferred (documented) |

## After M4

**M5:** finanças config + painel + 1 fonte (Nubank).
