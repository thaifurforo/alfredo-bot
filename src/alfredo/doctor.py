from __future__ import annotations

import argparse
import asyncio
import os
import sys
from pathlib import Path

from alfredo.config_paths import config_root, resolve_config_file
from alfredo.github_secrets import missing_secrets_report
from alfredo.ollama_client import check_ollama
from alfredo.smoke import run_smoke


def run_doctor(
    *,
    check_ollama_live: bool = True,
    run_smoke_test: bool = False,
    check_gh_secrets: bool = False,
) -> int:
    """Print setup checklist results. Exit 0 when required local env is present."""
    config_root()  # loads repo .env into process env
    issues: list[str] = []
    notes: list[str] = []

    if not os.environ.get("TELEGRAM_BOT_TOKEN", "").strip():
        issues.append("TELEGRAM_BOT_TOKEN — obrigatório para o bot")
    if not os.environ.get("TELEGRAM_CHAT_ID", "").strip():
        notes.append(
            "TELEGRAM_CHAT_ID — recomendado (arquiva/apaga, /revisar, notificações)"
        )

    google = (
        os.environ.get("GOOGLE_TOKEN_JSON", "").strip()
        or os.environ.get("GOOGLE_TOKEN_FILE", "").strip()
    )
    if not google:
        notes.append("GOOGLE_TOKEN_* — necessário no PC para /email e mutações Gmail")

    for path in (
        resolve_config_file("financas.yaml"),
        Path("jobs/email/run.py"),
        Path("data/exceptions/financas"),
    ):
        if not path.exists():
            issues.append(f"arquivo/pasta ausente: {path}")

    if check_ollama_live:
        base = os.environ.get("OLLAMA_BASE_URL", "http://127.0.0.1:11434").rstrip("/")
        ok = asyncio.run(check_ollama(base))
        if ok:
            notes.append(f"Ollama acessível em {base}")
        else:
            notes.append(
                f"Ollama inacessível em {base} — suba `ollama serve` para /ollama e /revisar"
            )

    if check_gh_secrets:
        missing_req, missing_opt, err = missing_secrets_report()
        if err:
            notes.append(err)
        else:
            if missing_req:
                issues.extend([f"GitHub secret ausente: {s}" for s in missing_req])
            if missing_opt:
                notes.append(
                    "Secrets opcionais ausentes: "
                    + ", ".join(missing_opt)
                    + " (ok se não usar Bradescard PDF / client no JSON)"
                )
            if not missing_req:
                notes.append("GitHub: secrets obrigatórios dos workflows presentes")

    notes.append(
        "Dispatch na nuvem: docs/operations/first-dispatch.md e docs/operations/mvp-checklist.md"
    )

    print("alfredo doctor")
    if issues:
        print("\nBloqueios:")
        for line in issues:
            print(f"  - {line}")
    if notes:
        print("\nNotas:")
        for line in notes:
            print(f"  - {line}")

    code = 1 if issues else 0

    if run_smoke_test:
        print()
        smoke_code = run_smoke()
        if smoke_code != 0:
            code = 1

    if code == 0:
        print("\nOK: ambiente local mínimo parece pronto. Rode `python -m alfredo`.")
    return code


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description="alfredo setup doctor")
    parser.add_argument(
        "--smoke",
        action="store_true",
        help="também roda alfredo-smoke (jobs com fixtures)",
    )
    parser.add_argument(
        "--gh-secrets",
        action="store_true",
        help="verifica secrets do Actions via gh (requer gh auth)",
    )
    parser.add_argument(
        "--no-ollama",
        action="store_true",
        help="não testa conexão com Ollama",
    )
    args = parser.parse_args(argv)
    raise SystemExit(
        run_doctor(
            check_ollama_live=not args.no_ollama,
            run_smoke_test=args.smoke,
            check_gh_secrets=args.gh_secrets,
        )
    )


if __name__ == "__main__":
    main(sys.argv[1:])