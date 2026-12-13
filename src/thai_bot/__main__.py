from __future__ import annotations

from thai_bot.config import load_settings
from thai_bot.telegram_app import build_application


def main() -> None:
    settings = load_settings()
    app = build_application(settings)
    app.run_polling(allowed_updates=["message"])


if __name__ == "__main__":
    main()
