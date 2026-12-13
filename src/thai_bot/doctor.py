from __future__ import annotations

import asyncio
import os
import sys
from pathlib import Path

from thai_bot.ollama_client import check_ollama


def run_doctor(*, check_ollama_live: bool = True) -> int:
    """Print setup checklist results. Exit 0 when required local env is present."""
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
        Path("config/financas.yaml"),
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

    notes.append(
        "Secrets de produção (CF, Drive, Bradescard) ficam no GitHub Actions — ver docs/setup-mvp-operacao.md"
    )

    print("thai-bot doctor")
    if issues:
        print("\nBloqueios:")
        for line in issues:
            print(f"  - {line}")
    if notes:
        print("\nNotas:")
        for line in notes:
            print(f"  - {line}")
    if not issues:
        print("\nOK: ambiente local mínimo parece pronto. Rode `python -m thai_bot`.")
    return 1 if issues else 0


def main() -> None:
    raise SystemExit(run_doctor())


if __name__ == "__main__":
    main()