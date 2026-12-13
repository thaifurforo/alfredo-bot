# Thai-bot M3 Full Email Rules + Commands Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Completar o job `email` do M2: regras determinísticas do prompt Grok, faxina de lidos na inbox, lixeira com hard guards, atualização de status no resumo, e comandos Telegram `concluí` / `arquiva` / `apaga`.

**Architecture:** Expandir `patterns.yaml` + `email_rules.classify` (incl. idade em dias). O job passa a processar não lidos **e** lidos na inbox. `trash` move para TRASH sob allowlist negativa. Comandos Telegram parseiam texto livre em PT-BR e mutam Gmail + `summary_state.json`. Sem LLM.

**Tech Stack:** Python 3.12+, PyYAML, Gmail API já no projeto, pytest, python-telegram-bot MessageHandler.

**Spec:** [docs/superpowers/specs/2026-03-12-thai-bot-design.md](../specs/2026-03-12-thai-bot-design.md) — marco **M3**.

## Global Constraints

- Nenhuma LLM pública; job 100% determinístico.
- Nunca marcar como lido; nunca enviar/responder; nunca mexer no filtro DLPCO.
- Nunca apagar: pedidos/compras/rastreio/imposto/fatura; Laurinha Lero; Duolingo em massa.
- Só criar label nova `Duolingo/Progresso` (demais labels já existentes no Gmail ou criadas se faltarem, exceto inventar labels fora da lista do spec).
- Não implementar terapia/finanças neste marco.
- Não editar `.cursor/plans/`.
- Telegram: PT-BR curto; gate por `TELEGRAM_CHAT_ID`.

---

## File map (M3)

| Path | Change |
|------|--------|
| `jobs/email/patterns.yaml` | Full rule set |
| `src/thai_bot/email_rules.py` | Age predicates; category helpers; trash safety |
| `src/thai_bot/gmail_client.py` | `list_inbox`, `trash_message`, maybe `get_message` |
| `jobs/email/run.py` | Process unread + read; trash; refresh statuses |
| `src/thai_bot/email_summary.py` | `set_status`, `get_item`, refresh helpers |
| `src/thai_bot/email_commands.py` | Parse `concluí` / `arquiva` / `apaga` |
| `src/thai_bot/telegram_app.py` | MessageHandler for natural commands |
| `tests/test_email_rules.py` | Expand |
| `tests/test_email_job.py` | Read faxina + trash + status refresh |
| `tests/test_email_commands.py` | Parser + apply |
| `tests/test_telegram_handlers.py` | Command wiring |
| `docs/setup-m2-gmail-cloudflare.md` or `jobs/email/README.md` | Document M3 commands |

---

### Task 1: Expand rule engine (age + trash safety predicates)

**Files:**
- Modify: `src/thai_bot/email_rules.py`
- Modify: `tests/test_email_rules.py`

**Interfaces:**
- Extend `EmailMessageView` with optional `age_days: float | None` (computed from `internal_date` ms epoch vs now; injectable `now` for tests).
- Rule fields already used: `from_contains`, `subject_regex`, `match`, `kind`, `label`, `reason`.
- Add optional: `min_age_days: float` (only match if age >= N), `max_age_days: float` (only if age < N), `category: str` for safety tags (`order_receipt`, `laurinha`, `duolingo`, `promo`, …).
- `is_trash_forbidden(msg, action) -> bool` — True if trash would violate hard guards (order/fatura keywords in subject, laurinha, duolingo mass).
- Keep `from_contains` addr-spec exact/substring rules from M2.

- [ ] **Step 1: Failing tests** for age gate (promo <7 days → skip if rule requires min_age_days=7; promo ≥7 → trash) and spoof still rejected.

- [ ] **Step 2: Implement age filters in `classify`**

- [ ] **Step 3: pytest pass; commit**

```bash
git commit -m "feat: add age gates and trash-safety helpers to email rules"
```

---

### Task 2: Full `patterns.yaml` (M3 rules)

**Files:**
- Modify: `jobs/email/patterns.yaml`
- Modify: `tests/test_email_rules.py` (parametrized cases for key senders)

**Rule order (first match wins) — encode the Grok prompt:**

1. **important_keep** (unread stays):
   - Contabilizei notas (`naoresponda@contabilizei.com.br`) → `Finanças/Contas`
   - Duolingo Update `support@duolingo.com` → `Suportes`
   - Subject/from heuristics for: OLX, Enjoei, security/alertas, vencimento/fatura a pagar (conservative subject_regex list documented in YAML comments)
2. **archive_label**:
   - GitHub (`noreply@github.com` OR subject `[GitHub]`) → `Dev/GitHub`
   - `hello@duolingo.com` progress → `Duolingo/Progresso` (only new label allowed to be created by name in docs)
   - Laurinha Lero newsletter → `Newsletter`
   - Generic confirmations/rastreio → `Compras/Pedidos` (subject_regex)
   - Paid receipts/faturas pagas → `Finanças/Contas`
   - Support desks → `Suportes`
3. **skip** (leave as-is): promotions with `max_age_days: 7` (category promo)
4. **trash** with `min_age_days: 7`: old promos/marketing, old verification codes, job alerts, free games, old Duolingo streak/lesson reminders, Duolingo marketing >7d

Keep YAML readable; prefer explicit from_contains over broad regex. Add comments that unmatched → skip (M2 behavior retained).

- [ ] **Step 1: Replace patterns.yaml**

- [ ] **Step 2: Tests for ≥6 representative messages**

- [ ] **Step 3: Commit**

```bash
git commit -m "feat: expand email patterns.yaml to full M3 rule set"
```

---

### Task 3: Gmail list inbox (read+unread) + trash

**Files:**
- Modify: `src/thai_bot/gmail_client.py`
- Modify: `tests/test_gmail_client.py`

**Interfaces:**
- `list_inbox(service, *, unread_only: bool | None = None, max_total: int = 500) -> list[EmailMessageView]`
  - `unread_only=True` → current `in:inbox is:unread`
  - `unread_only=False` → `in:inbox -is:unread` (read only)
  - `unread_only=None` → `in:inbox` (all)
- Keep `list_unread_inbox` as wrapper calling `list_inbox(..., unread_only=True)` for back-compat.
- `trash_message(service, msg_id: str) -> None` — `users.messages.trash` (not permanent delete).
- Still **no** mark_read / send.
- Populate `age_days` on views from `internalDate`.

- [ ] **Step 1–4: TDD parsing/age; commit**

```bash
git commit -m "feat: list read inbox messages and trash via Gmail API"
```

---

### Task 4: Job run — faxina + trash + status refresh

**Files:**
- Modify: `jobs/email/run.py`
- Modify: `src/thai_bot/email_summary.py`
- Modify: `tests/test_email_job.py`
- Modify: FakeGmail in tests to support `list_inbox` / `trash_message` / optional `list_read_inbox`

**Behavior:**
1. Process unread (as M2) with full rules; support `trash` kind → call `trash_message` unless `is_trash_forbidden` or dry_run; count `lixeira`.
2. Process **read** inbox messages with same rules (faxina): archive_label / trash / skip; do **not** append to summary for read-only faxina (summary is for importantes needing attention).
3. After mutations, `refresh_item_statuses(state, gmail)`:
   - For each summary item with status `em aberto`: if message/thread no longer in inbox → `arquivado`; if in trash → `apagado`; else stay `em aberto`.
   - Implementation may use `users.messages.get` or search by id; FakeGmail returns a status map.
4. Summary string: `email: N importantes, N arquivados, N lixeira, N ignorados` (+ optional `faxina: N`).
5. Never mark read.

- [ ] **Step 1: Failing tests** for trash, read faxina, status refresh, trash_forbidden skip

- [ ] **Step 2: Implement**

- [ ] **Step 3: Full email job tests pass**

- [ ] **Step 4: Commit**

```bash
git commit -m "feat: email job faxina, trash, and summary status refresh"
```

---

### Task 5: Parse Telegram commands `concluí` / `arquiva` / `apaga`

**Files:**
- Create: `src/thai_bot/email_commands.py`
- Create: `tests/test_email_commands.py`

**Interfaces:**
- `@dataclass CommandRequest`: `action: Literal["conclude","archive","trash"]`, `ids: list[int]`
- `parse_email_command(text: str) -> CommandRequest | None`
  - Accept: `concluí 1, 4 e 6`, `conclui 1 4 6`, `arquiva 2 e 5, apaga 3` → may return **one** action per message OR split into multiple requests; prefer: one message one verb (if mixed `arquiva… apaga…`, parse as two commands via `parse_email_commands` → `list[CommandRequest]`).
  - Spec example mixed: support `parse_email_commands` returning multiple.
- `apply_commands(requests, *, state, gmail, dry_run=False) -> str` summary PT-BR
  - `conclude`: set status `concluído` only (no Gmail mutation required)
  - `archive`: apply suggested label if any, archive, status `arquivado`
  - `trash`: if not forbidden, trash, status `apagado`
  - Unknown ids → mention in reply

- [ ] **Step 1–4: TDD; commit**

```bash
git commit -m "feat: parse and apply email summary Telegram commands"
```

---

### Task 6: Wire MessageHandler in Telegram app

**Files:**
- Modify: `src/thai_bot/telegram_app.py`
- Modify: `tests/test_telegram_handlers.py`
- Modify: `jobs/email/README.md` (document commands)
- Modify: `start_text()` to mention commands

**Behavior:**
- After chat_allowed, if text matches email commands, run `apply_commands` with live or injected gmail; write_summary; reply short PT-BR.
- Do not steal `/commands`.
- If GOOGLE token missing and command needs Gmail mutation, explain setup.

- [ ] **Step 1–4: TDD handler; commit**

```bash
git commit -m "feat: handle concluí/arquiva/apaga commands in Telegram"
```

---

### Task 7: M3 verification

- [ ] `pytest tests/ -q` all pass
- [ ] Only two “new” label names beyond M2 still within allowlist (`Duolingo/Progresso` + existing from spec)
- [ ] No terapia/finanças modules
- [ ] README/jobs/email docs mention M3 commands
- [ ] Commit doc tweaks if needed

---

## Plan self-review

| Spec M3 item | Task |
|--------------|------|
| Full organization rules | 1–2 |
| Faxina lidos | 4 |
| Lixeira com guards | 1, 3–4 |
| Status update on summary | 4 |
| Telegram concluí/arquiva/apaga | 5–6 |
| No mark-read / no send | 3–4, 6 |

## After M3

Next: **M4** job `terapia` + Drive.
