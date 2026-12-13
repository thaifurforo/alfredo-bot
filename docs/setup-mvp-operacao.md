# MVP thai-bot — colocar em operação

Marcos **M1–M7** estão no código. Este guia é a ordem prática para ligar tudo sem esquecer secrets nem Access.

**Spec:** [2026-03-12-thai-bot-design.md](superpowers/specs/2026-03-12-thai-bot-design.md) §11 (critérios de sucesso).

## 1. PC local (bot + Ollama)

1. [README](../README.md) — venv, `pip install -e ".[dev]"`, `.env` a partir de [.env.example](../.env.example).
2. `TELEGRAM_BOT_TOKEN` + `TELEGRAM_CHAT_ID` (obrigatório para `arquiva`/`apaga` e `/revisar`).
3. Ollama: `ollama serve`, `ollama pull` do modelo em `OLLAMA_MODEL`.
4. `thai-bot-doctor` (ou `python -m thai_bot.doctor`) — checagem rápida do `.env` e Ollama.
5. `thai-bot-smoke` — roda os três jobs com fixtures (sem OAuth); roda no CI também.
6. `python -m thai_bot` — teste `/ping`, `/ollama`, `/excecoes`.

## 2. Google OAuth (um token para os jobs)

Siga [setup-m2-gmail-cloudflare.md](setup-m2-gmail-cloudflare.md) (OAuth + token).

- **Email** precisa `gmail.modify`.
- **Terapia / finanças** são readonly na prática; o mesmo token costuma servir se já tiver escopos de leitura (+ Drive para terapia — [setup-m4](setup-m4-terapia-drive.md)).

Secret no GitHub: `GOOGLE_TOKEN_JSON` (+ `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET` se não estiverem no JSON).

## 3. Cloudflare Access (antes do primeiro deploy)

| Site | Project Pages | Hostnames protegidos |
|------|---------------|-------------------|
| Resumo e-mail | `thai-bot-email-summary` | apex + `*.thai-bot-email-summary.pages.dev` |
| Finanças | `thai-bot-financas` | apex + `*.thai-bot-financas.pages.dev` |

Nunca publicar `pages.dev` sem Access. Detalhes em [setup-m2](setup-m2-gmail-cloudflare.md), [setup-m5](setup-m5-financas.md).

Secrets: `CLOUDFLARE_API_TOKEN`, `CLOUDFLARE_ACCOUNT_ID`, `EMAIL_SUMMARY_URL`, `FINANCAS_PANEL_URL`.

## 4. Jobs na nuvem (ordem sugerida)

Runbook com comandos `gh workflow run`: [runbook-primeiro-dispatch.md](runbook-primeiro-dispatch.md).

| Job | Workflow | Primeiro passo |
|-----|----------|----------------|
| `email` | [email.yml](../.github/workflows/email.yml) | `workflow_dispatch`; depois cron 07:30 BRT |
| `terapia` | [terapia.yml](../.github/workflows/terapia.yml) | `DRIVE_TERAPIA_ROOT_ID`; dispatch no dia 1 |
| `financas` | [financas.yml](../.github/workflows/financas.yml) | Ajustar [config/financas.yaml](../config/financas.yaml); CSV Splitwise em `data/financas/splitwise_export.csv`; `BRADESCARD_PDF_PASSWORD` se usar PDF |

Finanças: modos **fechamento** (dia 1) e **conferencia** (último dia do mês) — [setup-m6](setup-m6-financas-sources.md).

## 5. Finanças / Marcos (regra que você validou)

Cartões **5607** e **thaicos**: 50/50 — sua metade nos gastos, metade do Marcos em **a receber** (você paga a fatura). Splitwise reduz duplicata — [setup-m5](setup-m5-financas.md).

## 6. Exceções e aprendizado (PC ligado)

1. Crons gravam dúvidas em `data/exceptions/<job>/` e no painel.
2. Telegram: `/excecoes`, `/revisar N` — Ollama sugere YAML.
3. Você confirma e commita em `config/` ou `patterns/` — próximo cron usa a regra (sem LLM na nuvem).

[setup-m7-exceptions.md](setup-m7-exceptions.md). Novos jobs: skill [thai-bot-new-job](../.cursor/skills/thai-bot-new-job/SKILL.md).

## 7. Checklist de sucesso (MVP)

- [ ] Access bloqueia visitante anônimo nos dois painéis
- [ ] `email` dispatch: Telegram com link do resumo
- [ ] `terapia` dispatch: salva no Drive ou avisa erro
- [ ] `financas` dispatch: painel atualizado + a receber coerente
- [ ] `/revisar` com Ollama no PC retorna sugestão
- [ ] Nenhum workflow chama API de LLM pública

## Depois do MVP (fora de escopo agora)

Reembolso Unimed, Calendar, PWA, OCR Splitwise — spec §12.