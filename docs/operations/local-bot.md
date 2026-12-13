# Local bot

1. Python 3.12+
2. `python -m venv .venv` and activate it
3. `pip install -e ".[dev]"`
4. Copy `.env.example` → `.env`. Set `TELEGRAM_BOT_TOKEN`, `TELEGRAM_CHAT_ID`, and `ALFREDO_CONFIG_ROOT` (path to your private config clone).
5. Install [Ollama](https://ollama.com), pull a model (`ollama pull llama3.2`)
6. Point config at your private files — [personalization.md](../personalization.md)
7. `alfredo-doctor`
8. `python -m alfredo`

Optional: `alfredo-smoke` (fixture jobs, no OAuth).
