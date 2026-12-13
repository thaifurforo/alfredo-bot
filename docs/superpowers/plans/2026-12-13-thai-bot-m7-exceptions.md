# Thai-bot M7 Exceptions + Ollama review + job skill Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Fila unificada de exceções em `data/exceptions/<job>/`, revisão local via Ollama (Telegram), e skill Cursor para criar jobs a partir de `jobs/_template`.

**Architecture:** Jobs gravam JSON mínimo (sem corpos/senhas). PC com bot Telegram lista e pede ao Ollama uma proposta de regra YAML. Usuário confirma via git. Skill documenta o factory loop. Sem LLM na nuvem.

**Tech Stack:** Python 3.12+, Ollama local (já em `ollama_client`), python-telegram-bot, pytest.

**Spec:** §4.3–4.4 / M7 — [2026-03-12-thai-bot-design.md](../specs/2026-03-12-thai-bot-design.md).

## Global Constraints

- Zero LLM na nuvem / Actions.
- Exceptions: metadados mínimos; nunca senha Bradescard nem corpo completo de e-mail.
- TELEGRAM_CHAT_ID gate para mutações / review.
- Não editar `.cursor/plans/`.

---

## File map

| Path | Responsibility |
|------|----------------|
| `src/thai_bot/exceptions_queue.py` | write / list / get / resolve |
| `src/thai_bot/exception_review.py` | build prompt + parse Ollama YAML suggestion |
| `src/thai_bot/telegram_app.py` | `/excecoes`, `/revisar` |
| `src/thai_bot/financas_panel.py` / job | also write to `data/exceptions/financas/` |
| `.cursor/skills/thai-bot-new-job/SKILL.md` | Cursor job factory |
| `docs/setup-m7-exceptions.md` | How to review |
| `data/exceptions/<job>/.gitkeep` | Tracked dirs |
| `tests/test_exceptions_queue.py` | |
| `tests/test_exception_review.py` | fake generate |
| `tests/test_telegram_handlers.py` | extend |

---

### Task 1: Exception queue

- `ExceptionItem` dataclass: id, job, kind, summary, payload (dict), status open/resolved, created_at
- `write_exception(job, kind, summary, payload, root=...) -> Path`
- `list_open(job=None)`, `get(job, id)`, `resolve(job, id)`
- Sanitize: strip keys matching password/secret/body_html

### Task 2: Ollama review helper

- `review_prompt(item) -> str` PT-BR, pede YAML pattern snippet
- `parse_suggestion(text) -> dict | None` extract fenced yaml
- `suggest_rule(item, generate_fn) -> str` human-readable reply

### Task 3: Telegram + financas wire + skill + docs

- Commands; update start_text to M7
- Financas write_panel also mirrors duvidas to exceptions queue
- Skill: copy template, patterns, workflow, tests, no LLM in job
- Full pytest; PR
