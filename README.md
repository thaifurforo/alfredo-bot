# thai-bot

Assistente pessoal local (Ollama) + jobs determinísticos na nuvem (Gmail, Drive, painéis em Cloudflare Access).

**MVP (M1–M7):** código completo — [colocar em operação](docs/setup-mvp-operacao.md). Especificação: [docs/superpowers/specs/2026-03-12-thai-bot-design.md](docs/superpowers/specs/2026-03-12-thai-bot-design.md).

## Setup (M1)

1. Python 3.12+
2. `python -m venv .venv` e ative o venv
3. `pip install -e ".[dev]"`
4. Copie `.env.example` → `.env` e preencha `TELEGRAM_BOT_TOKEN`
5. Instale [Ollama](https://ollama.com), puxe um modelo (`ollama pull llama3.2`)
6. `thai-bot-doctor` — checagem do ambiente
7. `python -m thai_bot`

## Setup (M2)

Gmail OAuth, o workflow diário, e Cloudflare Access: [docs/setup-m2-gmail-cloudflare.md](docs/setup-m2-gmail-cloudflare.md). GitHub Pages não é usado.

## Comandos (M3)

`/email` continua dry-run. No chat: `concluí`, `arquiva` e `apaga` com os números do resumo. Detalhe em [jobs/email/README.md](jobs/email/README.md).

## Setup (M4)

NFS-e terapia → Google Drive: [docs/setup-m4-terapia-drive.md](docs/setup-m4-terapia-drive.md).

## Setup (M5)

Painel finanças + fonte Nubank: [docs/setup-m5-financas.md](docs/setup-m5-financas.md).

## Setup (M6)

Itaú, Bradescard, Mercado Pago, Splitwise + crons: [docs/setup-m6-financas-sources.md](docs/setup-m6-financas-sources.md).

## Setup (M7)

Fila de exceções + revisão Ollama + skill de novos jobs: [docs/setup-m7-exceptions.md](docs/setup-m7-exceptions.md).

## Operação (checklist único)

Ordem de secrets, Access, dispatch e critérios de sucesso: [docs/setup-mvp-operacao.md](docs/setup-mvp-operacao.md). Comandos `gh`: [docs/runbook-primeiro-dispatch.md](docs/runbook-primeiro-dispatch.md).
