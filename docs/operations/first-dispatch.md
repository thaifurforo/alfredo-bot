# First GitHub Actions dispatch

Replace `OWNER/REPO` with your fork.

```text
alfredo-doctor
alfredo-smoke
alfredo-doctor --gh-secrets
```

Enable Actions. Put secrets on the repo (Telegram, Google, Cloudflare, Drive id, optional `PRIVATE_CONFIG_*`).

```text
gh workflow run email.yml --repo OWNER/REPO
gh workflow run terapia.yml --repo OWNER/REPO
gh workflow run financas.yml --repo OWNER/REPO
```

Confirm Access on Pages URLs before sharing them.
