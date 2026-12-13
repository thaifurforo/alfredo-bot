# M2 — Gmail OAuth and Cloudflare Access

The email job uses the Gmail API with scope `https://www.googleapis.com/auth/gmail.modify`. That scope is required to add labels and to archive (remove `INBOX`). This client does not mark mail read and does not send mail.

Later jobs (finanças, terapia) should use a readonly Gmail scope when they only need to read.

## 1. Google Cloud project

1. Open [Google Cloud Console](https://console.cloud.google.com/) and create or select a project.
2. Enable the **Gmail API** (APIs & Services → Library → Gmail API → Enable).
3. Configure the OAuth consent screen (APIs & Services → OAuth consent screen):
   - User type: External (or Internal if the account is on Workspace).
   - Add the Gmail account that owns the inbox as a **test user** while the app stays in Testing.
   - Add the scope `https://www.googleapis.com/auth/gmail.modify`.
4. Create an OAuth client (APIs & Services → Credentials → Create credentials → OAuth client ID):
   - Application type: **Desktop app**.
   - Download the client JSON. It contains `client_id` and `client_secret`. Do not commit this file.

## 2. One-time consent and refresh token

From a machine where you can open a browser, with this repo installed (`pip install -e ".[dev]"`):

```python
from google_auth_oauthlib.flow import InstalledAppFlow

flow = InstalledAppFlow.from_client_secrets_file(
    "client_secret.json",
    scopes=["https://www.googleapis.com/auth/gmail.modify"],
)
creds = flow.run_local_server(port=0, access_type="offline", prompt="consent")
print(creds.to_json())
```

`prompt="consent"` forces a refresh token. Copy the printed JSON. It should include `refresh_token`, `client_id`, `client_secret`, and `token_uri`.

Delete the local `client_secret.json` when you are done. Do not commit the token JSON.

## 3. Where to store the token

The client reads credentials in this order:

- `GOOGLE_TOKEN_JSON` — the authorized-user JSON as a single string (preferred in CI).
- Otherwise `GOOGLE_TOKEN_FILE` — path to that same JSON on disk.
- `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET` override `client_id` / `client_secret` inside the token JSON when set. If those fields are already in the token file, the env vars are optional.

GitHub Actions: store the full JSON as the repository secret `GOOGLE_TOKEN_JSON`. Also set `GOOGLE_CLIENT_ID` and `GOOGLE_CLIENT_SECRET` if you strip them from the token payload.

Locally, point `GOOGLE_TOKEN_FILE` at a path outside the repo (or a gitignored file).

## 4. GitHub Actions

Workflow: [`.github/workflows/email.yml`](../.github/workflows/email.yml).

It runs on `workflow_dispatch` and on the cron `30 10 * * *`. GitHub Actions cron is always UTC. 10:30 UTC is about 07:30 in `America/Sao_Paulo` (BRT, UTC−3). Brazil has not observed daylight saving time since 2019. If DST returns, this schedule stays at 10:30 UTC and the local clock time moves by one hour.

The workflow checks out the repo, installs this package on Python 3.12, writes `GOOGLE_TOKEN_JSON` to a `0600` file, and sets `GOOGLE_TOKEN_FILE`. It then runs the email job with `dry_run=False` (labels and archive). `python jobs/email/run.py` from a shell stays dry-run.

GitHub Pages is not used. The HTML under `sites/email-summary` is uploaded as the Actions artifact `email-summary`. When both Cloudflare secrets below are set, the same directory is published with:

```bash
npx wrangler pages deploy sites/email-summary --project-name=thai-bot-email-summary
```

If either Cloudflare secret is missing, deploy is skipped with a warning. Telegram is still notified.

Repository secrets:

| Secret | Required | Role |
| --- | --- | --- |
| `GOOGLE_TOKEN_JSON` | yes | Authorized-user JSON from section 2 |
| `TELEGRAM_BOT_TOKEN` | yes | Bot token for `thai_bot.notify.send_telegram_message` |
| `TELEGRAM_CHAT_ID` | yes | Chat that receives the one-line summary |
| `EMAIL_SUMMARY_URL` | yes | Public Cloudflare Access URL of the summary page |
| `CLOUDFLARE_API_TOKEN` | no | Pages deploy. Needs Account / Cloudflare Pages / Edit |
| `CLOUDFLARE_ACCOUNT_ID` | no | Account that owns the Pages project |

The Telegram text is one line: the job summary, a space, then `EMAIL_SUMMARY_URL`.

After the email job, the workflow commits `data/email/summary_state.json` and `sites/email-summary/index.html` back to this private repository when either file changed, as `github-actions[bot]`. That keeps sequential summary IDs (`next_id`) continuous across runs. The commit is skipped when neither file changed. Cloudflare Pages deploy still runs after that commit when both Cloudflare secrets are set. The tracked state file starts as `{"next_id": 1, "items": []}`.

## 5. Cloudflare Pages

Create a Direct Upload project named `thai-bot-email-summary` (Workers & Pages → Create → Pages → Direct Upload), or let the first `wrangler pages deploy` create it. [`wrangler.toml`](../wrangler.toml) sets `pages_build_output_dir` to `sites/email-summary`.

The production hostname looks like `thai-bot-email-summary.pages.dev`. Do not put that hostname on the public internet without Access. Do not enable GitHub Pages for this repo.

API token: My Profile → API Tokens → Create Token → Custom token. Permissions: Account, Cloudflare Pages, Edit. Scope it to this account.

## 6. Cloudflare Access

Access must restrict the summary site to the owner's email. Anyone else, including a person who knows the `pages.dev` URL, should get the Access login wall.

1. Zero Trust → Access → Applications → Add an application → Self-hosted.
2. Application domain: the Pages hostname (`thai-bot-email-summary.pages.dev`), all paths.
3. Identity provider: one-time PIN (email) is enough.
4. Policy: Action Allow, Include rule **Emails** equal to the owner's email only. Do not add an Everyone rule.
5. Session duration: a day is enough for a private page.
6. Copy the public URL you open in the browser (the Pages hostname behind Access) into the `EMAIL_SUMMARY_URL` secret.

Confirm in a private window that a different email is denied and the owner email receives a PIN and can read the summary.
