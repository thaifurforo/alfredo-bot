---
name: thai-bot-new-job
description: Create a new deterministic thai-bot job from jobs/_template — run.py, patterns, workflow, tests, exceptions. Use when adding a cron job, scaffolding a new jobs/<name>, or the user asks for a job factory / novo job.
---

# Thai-bot: novo job determinístico

## When to use

User wants a new cloud job (GitHub Actions cron) that **must not** call any public LLM. Local Ollama is only for reviewing `data/exceptions/<job>/` on the PC.

## Hard rules

- Copy from `jobs/_template/`; keep `run(ctx: JobContext) -> JobResult`.
- `run()` is deterministic — no Ollama, no OpenAI, no cloud LLM.
- Gmail: readonly unless the job is `email` (mutations with hard guards only).
- Exceptions → `thai_bot.exceptions_queue.write_exception` / `write_many` (sanitized; no passwords/bodies).
- Telegram notify: short PT-BR; gate on `TELEGRAM_CHAT_ID`.
- Secrets only via env / GitHub secrets; never commit `.env`.

## Checklist

1. **Scaffold**
   - `jobs/<name>/run.py` (from `_template`)
   - `jobs/<name>/README.md` — setup + guards
   - Optional `jobs/<name>/patterns.yaml` or `config/<name>.yaml`

2. **Library code** under `src/thai_bot/` for parsers/helpers; keep job thin.

3. **Tests**
   - `tests/test_<name>_job.py` load `run` via `importlib` (avoid colliding with template `run` module).
   - Fixtures in `fixtures/<name>/` — synthetic/anonymized only.

4. **Workflow**
   - `.github/workflows/<name>.yml` — `workflow_dispatch` first; cron after smoke.
   - Install `pip install -e .`; never pass secrets into logs.

5. **Exceptions**
   - On ambiguity/failure: append to `JobResult.exceptions` and/or `write_exception("<name>", ...)`.
   - Owner reviews with Telegram `/excecoes` + `/revisar N` (Ollama local) → commit rule to YAML → next cron.

6. **Docs**
   - Link setup from `README.md` if the job needs OAuth/secrets.
   - Update design milestone notes only if scope changes.

## Learning loop

```
cron (cloud, no LLM) → exception JSON
       ↓
PC + Telegram /revisar → Ollama sugere YAML
       ↓
human commit patterns/config → next cron uses rule
```

## Anti-patterns

- Calling LLM inside Actions / `run()`.
- Creating a second finance/email HTML site (reuse existing panels).
- Logging tokens, Bradescard password, or full email bodies.
