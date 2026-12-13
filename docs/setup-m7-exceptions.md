# Setup M7 — Fila de exceções + Ollama + skill de jobs

## Fila

Jobs gravam JSON sanitizado em `data/exceptions/<job>/exc-NNNN.json` (sem senhas / corpos de e-mail).

Finanças também espelha dúvidas do painel nessa fila (sem duplicar o mesmo `kind`+`summary` aberto).

## Telegram (PC ligado)

1. `python -m thai_bot` com Ollama no ar (`ollama serve` + modelo em `OLLAMA_MODEL`).
2. `/excecoes` — lista abertas.
3. `/revisar N` — Ollama sugere regra YAML (exige `TELEGRAM_CHAT_ID`).
4. Revise a sugestão, faça commit em `config/` ou `patterns/`, e deixe o próximo cron usar a regra.

Nenhuma LLM roda no GitHub Actions.

## Skill Cursor

[`.cursor/skills/thai-bot-new-job/SKILL.md`](../.cursor/skills/thai-bot-new-job/SKILL.md) — factory a partir de `jobs/_template`.
