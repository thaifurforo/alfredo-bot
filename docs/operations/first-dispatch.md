# First GitHub Actions dispatch

App repo (public): **`thaifurforo/alfredo-bot`**. Secrets stay on this repo. Private personal YAML lives in `alfredo-bot-config` via `PRIVATE_CONFIG_*`.

```text
alfredo-doctor
alfredo-smoke
alfredo-doctor --gh-secrets
```

Enable Actions. Put secrets on **`thaifurforo/alfredo-bot`** (Telegram, Google, Cloudflare, Drive id, `EMAIL_SUMMARY_URL`, `FINANCAS_PANEL_URL`, optional `PRIVATE_CONFIG_*`).

```text
gh workflow run email.yml --repo thaifurforo/alfredo-bot
gh workflow run terapia.yml --repo thaifurforo/alfredo-bot
gh workflow run financas.yml --repo thaifurforo/alfredo-bot
```

Confirm Access on Pages URLs before sharing them.

Forks: replace `thaifurforo/alfredo-bot` with your fork.
