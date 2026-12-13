# Stack

| Layer | Choice | Why |
|-------|--------|-----|
| Language | Python 3.12+ | Same code local and in Actions |
| Messaging | python-telegram-bot | Phone UX |
| LLM | Ollama (local) | No cloud LLM |
| Google | Gmail + Drive APIs | Readonly jobs except the email mutator |
| Scheduler | GitHub Actions cron | Free while the PC is off |
| Panels | Cloudflare Pages + Access | Private HTML |
| Config | YAML + env | No secrets in git |
| Tests | pytest | Fixtures only |
