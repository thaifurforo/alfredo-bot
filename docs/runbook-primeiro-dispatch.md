# Runbook — primeiro dispatch (Actions)

Repo: `thaifurforo/thai-bot`. Faça Access nos dois sites **antes** do deploy Pages (ver [setup-mvp-operacao.md](setup-mvp-operacao.md)).

## 0. Checagens locais

```powershell
pip install -e ".[dev]"
thai-bot-doctor
thai-bot-smoke
```

Com `gh` autenticado:

```powershell
thai-bot-doctor --gh-secrets
```

## 1. Secrets no GitHub

Configure em **Settings → Secrets and variables → Actions**. Lista mínima:

| Secret | Job |
|--------|-----|
| `GOOGLE_TOKEN_JSON` | email, terapia, financas |
| `GOOGLE_CLIENT_ID` / `GOOGLE_CLIENT_SECRET` | se não estiverem no JSON do token |
| `TELEGRAM_BOT_TOKEN` / `TELEGRAM_CHAT_ID` | todos (notify) |
| `CLOUDFLARE_API_TOKEN` / `CLOUDFLARE_ACCOUNT_ID` | email, financas (deploy) |
| `EMAIL_SUMMARY_URL` | email (link Access no Telegram) |
| `FINANCAS_PANEL_URL` | financas |
| `DRIVE_TERAPIA_ROOT_ID` | terapia |
| `BRADESCARD_PDF_PASSWORD` | financas (se usar PDF) |

## 2. Disparar na ordem

```powershell
gh workflow run email.yml
gh workflow run terapia.yml
gh workflow run financas.yml -f mode=fechamento
```

Acompanhar:

```powershell
gh run list --workflow=email.yml --limit 3
gh run watch
```

## 3. O que validar

- **email:** commit opcional em `data/email/summary_state.json` + deploy Pages; Telegram com `EMAIL_SUMMARY_URL`.
- **terapia:** Telegram só se salvou PDF ou falhou.
- **financas:** painel em `sites/financas`; Telegram com resumo + `FINANCAS_PANEL_URL`.

## 4. PC local

```powershell
python -m thai_bot
```

Telegram: `/excecoes`, `/revisar 1` (Ollama ligado).

## 5. Habilitar crons

Só depois dos três dispatches ok — os workflows já têm `schedule` em UTC (comentários BRT nos YAML).