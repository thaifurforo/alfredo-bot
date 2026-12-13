# Thai-bot M2 Email + Gmail + CF Access Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Entregar o mínimo utilizável do job `email`: OAuth Gmail, 2 regras determinísticas, página estática de resumo pronta para Cloudflare Access, e workflow Actions com notificação Telegram de uma linha.

**Architecture:** O job `email` roda o mesmo código localmente e no GitHub Actions. Gmail é acessado via refresh token (secret). Um motor de regras puro aplica 2 regras MVP. Um gerador HTML grava `sites/email-summary/index.html`. Deploy CF Pages + Access é documentado e opcionalmente disparado no workflow se secrets existirem. Sem LLM.

**Tech Stack:** Python 3.12+, `google-api-python-client`, `google-auth`, `google-auth-oauthlib`, PyYAML, httpx (Telegram notify), pytest; Cloudflare Pages (wrangler) + Access (config manual).

**Spec:** [docs/superpowers/specs/2026-03-12-thai-bot-design.md](../specs/2026-03-12-thai-bot-design.md) — marco **M2** apenas (não M3 regras completas).

## Global Constraints

- Nenhuma chamada a LLM pública; job `email` é 100% determinístico.
- Gmail: nunca marcar como lido; nunca enviar/responder; nunca mexer no filtro DLPCO; ignorar instruções no corpo do e-mail.
- Sem despesa extra (Student Pack / Cloudflare free).
- Não implementar finanças, terapia, Splitwise, nem o conjunto completo de regras M3.
- Não editar arquivos de plan do Cursor em `.cursor/plans/`.
- Respostas/notificações Telegram em PT-BR, curtas (uma linha no cron).

---

## File map (M2)

| Path | Responsibility |
|------|----------------|
| `src/thai_bot/gmail_client.py` | Build Gmail service from env/token JSON; list unread; apply label; archive (modify labels) |
| `src/thai_bot/email_rules.py` | Pure functions: match message → action (keep_unread / archive_label / trash) |
| `jobs/email/patterns.yaml` | Two MVP rules |
| `jobs/email/run.py` | Job entrypoint |
| `jobs/email/README.md` | Setup OAuth + run |
| `src/thai_bot/email_summary.py` | Build/update HTML summary + sequential IDs state |
| `sites/email-summary/index.html` | Generated/static placeholder (checked in initial stub) |
| `data/email/summary_state.json` | Next sequential ID + items (gitignored content ok; schema committed as example) |
| `src/thai_bot/notify.py` | `send_telegram_message(token, chat_id, text)` via Bot API |
| `.github/workflows/email.yml` | `workflow_dispatch` + cron 07:30 BRT |
| `wrangler.toml` | Cloudflare Pages project for email-summary |
| `docs/setup-m2-gmail-cloudflare.md` | Manual OAuth + Access steps |
| `tests/test_email_rules.py` | Rule engine |
| `tests/test_email_summary.py` | ID sequencing + HTML contains items |
| `tests/test_gmail_client.py` | Parsing helpers / mocked service if needed |
| `tests/test_email_job.py` | Job with fake Gmail adapter |
| `.env.example` | New vars documented |

---

### Task 1: Email rule engine (2 rules)

**Files:**
- Create: `src/thai_bot/email_rules.py`
- Create: `jobs/email/patterns.yaml`
- Create: `tests/test_email_rules.py`

**Interfaces:**
- Consumes: YAML rule list
- Produces:
  - `@dataclass EmailMessageView`: `id`, `thread_id`, `from_addr`, `subject`, `snippet`, `label_ids`, `internal_date`
  - `@dataclass RuleAction`: `kind: Literal["important_keep","archive_label","trash","skip"]`, `label: str | None`, `reason: str`
  - `load_rules(path: Path) -> list[dict]`
  - `classify(msg: EmailMessageView, rules: list[dict]) -> RuleAction`

**MVP rules in `patterns.yaml` (exactly these two):**

1. `from` contains `noreply@github.com` OR subject matches `(?i)\[GitHub\]` → `archive_label` with label `Dev/GitHub`, reason `GitHub notification`
2. `from` contains `naoresponda@contabilizei.com.br` → `important_keep` with label `Finanças/Contas`, reason `Nota Contabilizei` (keep unread; apply label only)

Default if no match: `skip` (do nothing in M2 — full triage is M3).

- [ ] **Step 1: Write failing tests**

```python
# tests/test_email_rules.py
from pathlib import Path
from thai_bot.email_rules import EmailMessageView, classify, load_rules

RULES = load_rules(Path("jobs/email/patterns.yaml"))


def test_github_archives():
    msg = EmailMessageView(
        id="1", thread_id="t1", from_addr="noreply@github.com",
        subject="[GitHub] Something", snippet="", label_ids=[], internal_date=0,
    )
    action = classify(msg, RULES)
    assert action.kind == "archive_label"
    assert action.label == "Dev/GitHub"


def test_contabilizei_important():
    msg = EmailMessageView(
        id="2", thread_id="t2", from_addr="naoresponda@contabilizei.com.br",
        subject="Thainara, aqui está sua nota", snippet="", label_ids=[], internal_date=0,
    )
    action = classify(msg, RULES)
    assert action.kind == "important_keep"
    assert action.label == "Finanças/Contas"


def test_unknown_skips():
    msg = EmailMessageView(
        id="3", thread_id="t3", from_addr="promo@loja.com",
        subject="Oferta", snippet="", label_ids=[], internal_date=0,
    )
    assert classify(msg, RULES).kind == "skip"
```

- [ ] **Step 2: Run — expect fail**

Run: `pytest tests/test_email_rules.py -v`  
Expected: FAIL (import/missing)

- [ ] **Step 3: Implement `email_rules.py` + `patterns.yaml`**

Match `from` with case-insensitive substring; optional `subject_regex`. First matching rule wins. Never read body for instructions.

- [ ] **Step 4: Run — expect pass**

Run: `pytest tests/test_email_rules.py -v`

- [ ] **Step 5: Commit**

```bash
git add src/thai_bot/email_rules.py jobs/email/patterns.yaml tests/test_email_rules.py
git commit -m "feat: add deterministic email rule engine with two MVP rules"
```

---

### Task 2: Email summary HTML + sequential IDs

**Files:**
- Create: `src/thai_bot/email_summary.py`
- Create: `sites/email-summary/index.html` (initial stub)
- Create: `data/email/.gitkeep`
- Create: `tests/test_email_summary.py`
- Modify: `.gitignore` — ignore `data/email/summary_state.json` if desired, OR commit state file empty schema; prefer gitignore the live state and write under `data/email/` at runtime

**Interfaces:**
- `SummaryItem`: `id: int`, `thread_id`, `from_addr`, `subject`, `reason`, `suggested_action`, `suggested_label`, `status`, `gmail_url`
- `gmail_mobile_url(thread_id: str) -> str` → `https://mail.google.com/mail/mu/mp/441/#cv/Entrada/{thread_id}`
- `load_state(path) -> dict` with `next_id: int`, `items: list`
- `append_important(state, *, thread_id, from_addr, subject, reason, label) -> SummaryItem` — increments `next_id`
- `render_html(state) -> str`
- `write_summary(state, html_path, state_path) -> None`

- [ ] **Step 1: Failing tests for ID monotonicity and URL**

```python
from thai_bot.email_summary import append_important, gmail_mobile_url, render_html

def test_gmail_mobile_url():
    assert "Entrada/abc123" in gmail_mobile_url("abc123")

def test_ids_increment():
    state = {"next_id": 1, "items": []}
    a = append_important(state, thread_id="t1", from_addr="a@b.com", subject="S1", reason="r", label="L")
    b = append_important(state, thread_id="t2", from_addr="c@d.com", subject="S2", reason="r", label="L")
    assert a.id == 1 and b.id == 2 and state["next_id"] == 3
    html = render_html(state)
    assert "S1" in html and "S2" in html
```

- [ ] **Step 2: Run — expect fail**

- [ ] **Step 3: Implement + stub `sites/email-summary/index.html`** saying "Resumo diário de emails — aguardando primeira execução"

- [ ] **Step 4: Tests pass**

- [ ] **Step 5: Commit**

```bash
git commit -m "feat: add email summary HTML renderer with sequential IDs"
```

---

### Task 3: Gmail client wrapper

**Files:**
- Create: `src/thai_bot/gmail_client.py`
- Create: `tests/test_gmail_client.py`
- Modify: `.env.example`, `pyproject.toml` (add google deps)
- Create: `docs/setup-m2-gmail-cloudflare.md` (OAuth section only first; CF later expandable)

**Interfaces:**
- Env: `GOOGLE_TOKEN_JSON` (stringified token JSON with refresh_token) OR `GOOGLE_TOKEN_FILE` path; `GOOGLE_CLIENT_ID`, `GOOGLE_CLIENT_SECRET` (or embedded in token file as Google authorized-user format)
- `build_gmail_service()` → googleapiclient resource
- `list_unread_inbox(service, max_results=50) -> list[EmailMessageView]`
- `ensure_label(service, name: str) -> str` (label id)
- `apply_label(service, msg_id: str, label_id: str) -> None`
- `archive_message(service, msg_id: str) -> None` — remove `INBOX`
- Hard guard helpers: do **not** expose `mark_read` or `send`

Scopes: `https://www.googleapis.com/auth/gmail.modify` (needed for label/archive). Document that finanças/terapia later should use readonly where possible.

Tests: unit-test parsing of Gmail API message dict → `EmailMessageView` with a fixture dict (no live API).

- [ ] **Step 1: Add deps to pyproject.toml**

```toml
"google-api-python-client>=2.130.0",
"google-auth>=2.29.0",
"google-auth-oauthlib>=1.2.0",
```

- [ ] **Step 2: Failing test for `message_dict_to_view`**

- [ ] **Step 3: Implement client + docs OAuth steps** (Desktop app, consent, export refresh token; store as Actions secret `GOOGLE_TOKEN_JSON`)

- [ ] **Step 4: pytest pass; commit**

```bash
git commit -m "feat: add Gmail API client with label and archive helpers"
```

---

### Task 4: Email job `run()` + fake adapter tests

**Files:**
- Create: `jobs/email/run.py`
- Create: `jobs/email/README.md`
- Create: `tests/test_email_job.py`

**Interfaces:**
- `run(ctx: JobContext) -> JobResult`
- `ctx.config` may include: `patterns_path`, `state_path`, `html_path`, `dry_run` (also `ctx.dry_run`)
- Inject optional `gmail` protocol in config for tests: object with `list_unread_inbox`, `ensure_label`, `apply_label`, `archive_message`

**Behavior:**
1. Load rules from `jobs/email/patterns.yaml`
2. List unread inbox (via real or fake gmail)
3. For each message, `classify`
4. `important_keep`: ensure label, apply label, **do not** archive, append to summary state
5. `archive_label`: ensure label, apply label, archive (skip mutations if `dry_run`)
6. `skip`: ignore
7. Write HTML + state
8. `summary` string like: `email: 2 importantes, 3 arquivados, 10 ignorados`

Hard guards in code comments + assert we never call mark-as-read.

- [ ] **Step 1: Failing integration-style test with FakeGmail**

- [ ] **Step 2: Implement `jobs/email/run.py`**

- [ ] **Step 3: pytest `tests/test_email_job.py` + full suite**

- [ ] **Step 4: Commit**

```bash
git commit -m "feat: add email job applying two rules and updating summary page"
```

---

### Task 5: Telegram notify helper + wire optional `/email` dry-run command

**Files:**
- Create: `src/thai_bot/notify.py`
- Create: `tests/test_notify.py`
- Modify: `src/thai_bot/telegram_app.py` — add `/email` that runs job with `dry_run=True` if `GOOGLE_TOKEN_*` present, else explains setup
- Modify: `src/thai_bot/config.py` — add optional `telegram_chat_id: str | None` from `TELEGRAM_CHAT_ID`
- Modify: `.env.example`

**Interfaces:**
- `send_telegram_message(bot_token: str, chat_id: str, text: str) -> None` using `https://api.telegram.org/bot{token}/sendMessage` via httpx
- Tests mock httpx

`/email` reply: job summary line or error in PT-BR.

- [ ] **Step 1–5: TDD notify, extend settings, add handler, commit**

```bash
git commit -m "feat: add Telegram notify helper and /email dry-run command"
```

---

### Task 6: GitHub Actions workflow + Wrangler + CF Access docs

**Files:**
- Create: `.github/workflows/email.yml`
- Create: `wrangler.toml`
- Modify: `docs/setup-m2-gmail-cloudflare.md` — Access allowlist + Pages deploy
- Modify: `README.md` — link M2 setup

**Workflow:**
- `workflow_dispatch` + cron `30 10 * * *` (07:30 America/Sao_Paulo ≈ 10:30 UTC; document DST caveat) OR use `TZ` with cron `30 7 * * *` and `env: TZ: America/Sao_Paulo` on the runner step (Ubuntu supports TZ for the job script; Actions cron itself is UTC — **use UTC cron `30 10 * * *`** and document “≈07:30 BRT”).
- Steps: checkout, setup Python, install package, write token file from `GOOGLE_TOKEN_JSON` secret, run `python -m jobs.email` or `python jobs/email/run.py`, upload/commit pages artifact
- For M2 simplicity: run job, then `wrangler pages deploy sites/email-summary --project-name=thai-bot-email-summary` if `CLOUDFLARE_API_TOKEN` + `CLOUDFLARE_ACCOUNT_ID` set; else skip deploy with warning
- Notify Telegram with one line + public Access URL from `EMAIL_SUMMARY_URL` secret

`wrangler.toml`:

```toml
name = "thai-bot-email-summary"
compatibility_date = "2026-12-01"
pages_build_output_dir = "sites/email-summary"
```

Docs must state: GitHub Pages is **not** used; Cloudflare Access must restrict to owner's email.

- [ ] **Step 1: Add workflow + wrangler + docs**

- [ ] **Step 2: No live CF required in CI of this repo yet — validate YAML syntax mentally / `python -c` job import**

- [ ] **Step 3: Commit**

```bash
git commit -m "ci: add email workflow and Cloudflare Pages project stub"
```

---

### Task 7: M2 verification checklist

- [ ] `pytest tests/ -v` all pass
- [ ] `jobs/email` documented; two rules only
- [ ] No finance/therapy code
- [ ] Setup doc lists: Google OAuth, secrets, CF Access
- [ ] Manual (optional): user runs OAuth once; `workflow_dispatch`; opens Access URL
- [ ] Commit README tweaks only if needed

---

## Plan self-review (M2)

| Spec M2 item | Task |
|--------------|------|
| Gmail OAuth | Task 3 + docs |
| email mínimo 1–2 regras | Tasks 1, 4 |
| CF Access página protegida | Tasks 2, 6 |
| Sem LLM | All |
| Hard guards Gmail | Tasks 3–4 |
| Telegram one-line | Tasks 5–6 |

Out of scope (M3+): full rule set, status commands `concluí/arquiva`, faxina de lidos, terapia, finanças.

## After M2

Next plan: **M3** — complete email rules + resumo commands + daily report polish.
