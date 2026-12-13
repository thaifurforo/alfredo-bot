from __future__ import annotations

import subprocess

# Secrets referenced by .github/workflows (union). Optional ones marked in OPTIONAL.
REQUIRED_SECRETS = (
    "GOOGLE_TOKEN_JSON",
    "TELEGRAM_BOT_TOKEN",
    "TELEGRAM_CHAT_ID",
    "CLOUDFLARE_API_TOKEN",
    "CLOUDFLARE_ACCOUNT_ID",
    "EMAIL_SUMMARY_URL",
    "FINANCAS_PANEL_URL",
    "DRIVE_TERAPIA_ROOT_ID",
)

OPTIONAL_SECRETS = (
    "GOOGLE_CLIENT_ID",
    "GOOGLE_CLIENT_SECRET",
    "BRADESCARD_PDF_PASSWORD",
)


def list_github_secret_names() -> set[str] | None:
    """Return secret names in the repo, or None if gh is unavailable."""
    try:
        proc = subprocess.run(
            ["gh", "secret", "list"],
            check=False,
            capture_output=True,
            text=True,
            timeout=30,
        )
    except (OSError, subprocess.TimeoutExpired):
        return None
    if proc.returncode != 0:
        return None
    names: set[str] = set()
    for line in proc.stdout.splitlines():
        line = line.strip()
        if not line:
            continue
        # gh prints: NAME  updated ...
        names.add(line.split()[0])
    return names


def missing_secrets_report() -> tuple[list[str], list[str], str | None]:
    """
    Returns (missing_required, missing_optional, error_message).
    error_message set when gh could not list secrets.
    """
    found = list_github_secret_names()
    if found is None:
        return [], [], "gh secret list falhou (instale gh e faça gh auth login)"
    missing_req = [s for s in REQUIRED_SECRETS if s not in found]
    missing_opt = [s for s in OPTIONAL_SECRETS if s not in found]
    return missing_req, missing_opt, None