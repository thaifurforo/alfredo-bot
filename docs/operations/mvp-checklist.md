# MVP go-live checklist

Repos: **`thaifurforo/alfredo-bot`** (public) holds code + GitHub Secrets. Personal YAML stays in private **`alfredo-bot-config`**.

1. [local-bot.md](local-bot.md) — venv, `.env`, `alfredo-doctor`.
2. `TELEGRAM_BOT_TOKEN` + `TELEGRAM_CHAT_ID` (repo secrets + local `.env`).
3. [gmail-cloudflare.md](gmail-cloudflare.md) — OAuth + Access **before** Pages.
4. Private config — [personalization.md](../personalization.md).
5. Dispatch jobs — [first-dispatch.md](first-dispatch.md).
6. [terapia-drive.md](terapia-drive.md), [financas.md](financas.md), [exceptions.md](exceptions.md).

Success: doctor OK, smoke green, Access on both panels, Telegram `/ping`.
