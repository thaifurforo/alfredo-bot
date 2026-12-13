# Alfredo

**Alfredo** is a personal-ops butler. The name nods to **Alfred**, Batman’s butler: several quiet jobs (mail, invoices, money, exceptions) instead of one flashy chatbot.

The GitHub repository is **[`thaifurforo/alfredo-bot`](https://github.com/thaifurforo/alfredo-bot)** (public) — Telegram bot plus deterministic GitHub Actions. Secrets and Actions live there; personal YAML stays in private `alfredo-bot-config`. The product is the butler: Ollama stays on your PC; the cloud never calls a public LLM; panels sit behind Cloudflare Access.

## Quickstart

1. Python 3.12+
2. `python -m venv .venv` and activate it
3. `pip install -e ".[dev]"`
4. Copy `.env.example` → `.env` (`TELEGRAM_BOT_TOKEN`, `ALFREDO_CONFIG_ROOT`)
5. Install [Ollama](https://ollama.com) and pull a model
6. `alfredo-doctor`
7. `python -m alfredo`

Fixture jobs: `alfredo-smoke`. Tests: `pytest tests/ -q`.

## Use it for yourself

Do not commit salaries, names, or OAuth tokens here. Copy [`config/examples/`](config/examples/) into a **private** repo (`alfredo-bot-config`) or `config/local/` and set `ALFREDO_CONFIG_ROOT`. Full contract: [docs/personalization.md](docs/personalization.md).

Operations (Gmail, Access, jobs): [docs/README.md](docs/README.md).

## Map

| | |
|--|--|
| What / why | [.milestones/mvp/prd.md](.milestones/mvp/prd.md) |
| How it is built | [.catalog/architecture.md](.catalog/architecture.md) |
| Agents | [AGENTS.md](AGENTS.md) |
| Contribute | [docs/contributing.md](docs/contributing.md) |
