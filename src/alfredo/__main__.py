from __future__ import annotations

from alfredo.config import load_settings
from alfredo.telegram_app import build_application


def main() -> None:
    settings = load_settings()
    app = build_application(settings)
    app.run_polling(allowed_updates=["message"])


if __name__ == "__main__":
    main()
