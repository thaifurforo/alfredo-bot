# M2 — Gmail OAuth (Cloudflare later)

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

## 4. Cloudflare

Access allowlist and Pages deploy are not part of this step. Add them when the email summary site is published.
