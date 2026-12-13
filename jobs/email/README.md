# Job email

Deterministic inbox triage for two rules in `patterns.yaml`. No LLM. This job never marks mail as read and never sends or replies. Archive removes `INBOX` only.

## OAuth

Follow [docs/setup-m2-gmail-cloudflare.md](../../docs/setup-m2-gmail-cloudflare.md). Set `GOOGLE_TOKEN_JSON` or `GOOGLE_TOKEN_FILE`. Set `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET` when they are not already inside the token JSON.

## Run

From the repo root, with the package installed:

```bash
python jobs/email/run.py
```

That entrypoint lists unread mail with `dry_run=True` (no labels, no archive, no new summary rows) and prints one line:

`email: N importantes, N arquivados, N ignorados`

It still rewrites `sites/email-summary/index.html` and `data/email/summary_state.json` from the current state file.

To apply labels and archive for real, call `run(JobContext(dry_run=False))`. `ctx.config` may set `patterns_path`, `state_path`, `html_path`, `dry_run`, and `gmail` (optional adapter with `list_unread_inbox`, `ensure_label`, `apply_label`, `archive_message`).

Rules:

- `important_keep` — add the label, leave the message in the inbox unread, append a row to the summary.
- `archive_label` — add the label, then archive.
- `skip` — ignore.
- `dry_run` (`ctx.dry_run` or `config["dry_run"]`) — count only; no Gmail writes and no new summary rows.
