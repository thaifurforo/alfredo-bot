# M2 — Gmail OAuth and Cloudflare Access

The email job uses the Gmail API with scope `https://www.googleapis.com/auth/gmail.modify`. That scope is required to add labels and to archive (remove `INBOX`). This client does not mark mail read and does not send mail.

Later jobs (finanças, terapia) should use a readonly Gmail scope when they only need to read.

## 1. Google Cloud project

1. Open [Google Cloud Console](https://console.cloud.google.com/) and create or select a project.
2. Enable the **Gmail API** (APIs & Services → Library → Gmail API → Enable).
3. Configure the OAuth consent screen (APIs & Services → OAuth consent screen):
   - User type: **External** for a personal Gmail account, or **Internal** if the account is on Workspace.
   - Add the scope `https://www.googleapis.com/auth/gmail.modify`.
   - **Publish** the app (OAuth consent screen → Publish app, so status is In production) before you depend on the refresh token. While the screen stays in **Testing**, Google expires refresh tokens after 7 days and the scheduled job stops. A Desktop client for personal use should be published, or Internal on Workspace. The owner can keep using an unverified production app; the unverified-app warning is expected for a private bot. Google verification is for offering the app to other people. If you must stay in Testing, add the inbox account as a test user and plan to mint a new refresh token every week.
4. Create an OAuth client (APIs & Services → Credentials → Create credentials → OAuth client ID):
   - Application type: **Desktop app** (personal / installed). Do not use a Web client for this job.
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

The workflow checks out the repo, installs this package on Python 3.12, and writes `GOOGLE_TOKEN_JSON` to a `0600` file under the runner temp directory. `GOOGLE_TOKEN_FILE` is set only on the email job step. It is not written to `GITHUB_ENV`, so later steps (including Wrangler) do not receive the token path. The job runs with `dry_run=False` (labels and archive). `python jobs/email/run.py` from a shell stays dry-run.

GitHub Pages is not used. The HTML under `sites/email-summary` is uploaded as the Actions artifact `email-summary`. When both Cloudflare secrets below are set, the same directory is published with:

```bash
npx --yes wrangler@4.173.1 pages deploy sites/email-summary --project-name=thai-bot-email-summary
```

If either Cloudflare secret is missing, deploy is skipped with a warning. Telegram is still notified.

Repository secrets:

| Secret | Required | Role |
| --- | --- | --- |
| `GOOGLE_TOKEN_JSON` | yes | Authorized-user JSON from section 2 |
| `TELEGRAM_BOT_TOKEN` | yes | Bot token for `thai_bot.notify.send_telegram_message` |
| `TELEGRAM_CHAT_ID` | yes | Chat that receives the one-line summary |
| `EMAIL_SUMMARY_URL` | yes | Access-protected URL of the summary page (apex or a hostname already covered by the Access app). Not an open `pages.dev` link. |
| `CLOUDFLARE_API_TOKEN` | no | Pages deploy. Needs Account / Cloudflare Pages / Edit |
| `CLOUDFLARE_ACCOUNT_ID` | no | Account that owns the Pages project |

On success, the Telegram text is one line: the job summary, a space, then `EMAIL_SUMMARY_URL`. On failure, the workflow sends a fixed Portuguese line and does not include the exception, the token, or other secrets.

Repository secrets authenticate the workflow. They do not decide who can open the published HTML. Only Cloudflare Access does that. A complete secret set with no Access policy still leaves the summary readable by anyone who has the URL.

After the email job, the workflow commits `data/email/summary_state.json` and `sites/email-summary/index.html` back to this private repository when either file changed, as `github-actions[bot]`. That keeps sequential summary IDs (`next_id`) continuous across runs. The commit is skipped when neither file changed. Cloudflare Pages deploy still runs after that commit when both Cloudflare secrets are set. The tracked state file starts as `{"next_id": 1, "items": []}`.

## 5. Cloudflare Pages

Finish [Cloudflare Access](#6-cloudflare-access) for the apex and the preview wildcard **before** the first deploy. The first `wrangler pages deploy` publishes those hostnames immediately.

Create a Direct Upload project named `thai-bot-email-summary` (Workers & Pages → Create → Pages → Direct Upload), or let the first `wrangler pages deploy` create it. [`wrangler.toml`](../wrangler.toml) sets `pages_build_output_dir` to `sites/email-summary`. The workflow pins Wrangler `4.173.1`.

The production hostname looks like `thai-bot-email-summary.pages.dev`. Preview deploys use `<hash>.thai-bot-email-summary.pages.dev`. Do not put either hostname on the public internet without Access. Do not enable GitHub Pages for this repo.

API token: My Profile → API Tokens → Create Token → Custom token. Permissions: Account, Cloudflare Pages, Edit. Scope it to this account.

## 6. Cloudflare Access

Create the Access application **before the first deploy**. Wrangler publishes the production hostname and preview hostnames as soon as the first upload succeeds. Secrets in GitHub are not a substitute for this policy.

Access must restrict the summary site to the owner's email. Anyone else, including a person who knows a `pages.dev` URL, should get the Access login wall.

1. Zero Trust → Access → Applications → Add an application → Self-hosted.
2. Add both hostnames, all paths, on that application (or two applications with the same policy) before `wrangler pages deploy`:
   - Apex: `thai-bot-email-summary.pages.dev`
   - Wildcard: `*.thai-bot-email-summary.pages.dev` (preview URLs such as `<hash>.thai-bot-email-summary.pages.dev`)
3. Identity provider: one-time PIN (email) is enough.
4. Policy: Action Allow, Include rule **Emails** equal to the owner's email only. Do not add an Everyone rule.
5. Session duration: a day is enough for a private page.
6. Put a URL that this Access app already covers into the `EMAIL_SUMMARY_URL` secret. Do not point it at a hostname that is not in the application.

Confirm in a private window that a different email is denied on both the apex and a preview hostname, and that the owner email receives a PIN and can read the summary.
