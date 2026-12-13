# Job email

Deterministic inbox triage from `patterns.yaml` (`important_keep`, `archive_label`, `skip`, `trash`). No LLM. This job never marks mail as read and never sends or replies. Archive removes `INBOX` only. Trash moves a message to the bin and never deletes it.

## OAuth

Follow [docs/operations/gmail-cloudflare.md](../../docs/operations/gmail-cloudflare.md). Set `GOOGLE_TOKEN_JSON` or `GOOGLE_TOKEN_FILE`. Set `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET` when they are not already inside the token JSON.

## Run

From the repo root, with the package installed:

```bash
python jobs/email/run.py
```

That entrypoint lists unread mail with `dry_run=True` (no labels, no archive, no new summary rows) and prints one line:

`email: N importantes, N arquivados, N lixeira, N ignorados` (and `, faxina: N` when read mail was cleaned)

It still rewrites `sites/email-summary/index.html` and `data/email/summary_state.json` from the current state file.

To apply labels and archive for real, call `run(JobContext(dry_run=False))`. `ctx.config` may set `patterns_path`, `state_path`, `html_path`, `dry_run`, and `gmail` (optional adapter with `list_unread_inbox`, `ensure_label`, `apply_label`, `archive_message`).

Rules:

- `important_keep` — add the label, leave the message in the inbox unread, append a row to the summary.
- `archive_label` — add the label, then archive.
- `skip` — ignore.
- `trash` — move to the bin when the hard guard allows it. Never deletes, and never touches protected mail.
- `dry_run` (`ctx.dry_run` or `config["dry_run"]`) — count only; no Gmail writes and no new summary rows.

## Telegram

`/email` stays a dry-run of this job. Natural-language messages (not slash commands) update the summary page:

- `concluí 1, 4 e 6` — mark those rows `concluído`. No Gmail change.
- `arquiva 2 e 5` — apply the suggested label when there is one, then archive. Status `arquivado`.
- `apaga 3` — trash when the hard guard allows it. Status `apagado`.

`arquiva` and `apaga` need `GOOGLE_TOKEN_JSON` or `GOOGLE_TOKEN_FILE`. `concluí` rewrites the summary without a token. A message can mix verbs (`arquiva 2 e 5, apaga 3`).

`concluí` writes `sites/email-summary/index.html` and `data/email/summary_state.json` on the machine that runs the bot. Cloudflare Pages does not see that write. The hosted page updates on the next GitHub Actions email run, which deploys `sites/email-summary`, unless you redeploy that folder yourself. Telegram does not deploy.

`TELEGRAM_CHAT_ID` chooses the only chat the bot accepts. Leaving it unset is insecure: every chat is accepted. `arquiva` and `apaga` are refused until it is set. `concluí` still updates the local summary.
