#!/usr/bin/env python3
"""Fail if personal identifiers or old product names leak into the public tree."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

FORBIDDEN = [
    "thai-bot",
    "thai_bot",
    "thaifurforo",
    "thainara",
    "thaicos",
    "thaif",
    "larissa",
    "5607",
]

# Allowed historical mention of the previous product name (one changelog).
ALLOW_THAI_BOT = {
    ROOT / ".milestones" / "open-source-prep" / "us-03-rename" / "changelog.md",
}

SKIP_DIRS = {
    ".git",
    ".venv",
    "__pycache__",
    ".pytest_cache",
    ".mypy_cache",
    "dist",
    ".egg-info",
}


def main() -> int:
    hits: list[str] = []
    for path in ROOT.rglob("*"):
        if not path.is_file():
            continue
        if any(part in SKIP_DIRS or part.endswith(".egg-info") for part in path.parts):
            continue
        if path.name == "check_public_tree.py":
            continue
        if path.suffix.lower() not in {
            ".py",
            ".md",
            ".yml",
            ".yaml",
            ".toml",
            ".txt",
            ".csv",
            ".html",
            ".json",
            ".example",
        } and path.name not in {".env.example", "AGENTS.md"}:
            continue
        try:
            text = path.read_text(encoding="utf-8")
        except UnicodeDecodeError:
            continue
        lower = text.casefold()
        for term in FORBIDDEN:
            if term not in lower:
                continue
            if term in {"thai-bot", "thai_bot"} and path.resolve() in {
                p.resolve() for p in ALLOW_THAI_BOT
            }:
                continue
            rel = path.relative_to(ROOT).as_posix()
            hits.append(f"{rel}: contains {term!r}")
            break
    if hits:
        print("Public-tree leak check failed:")
        for line in hits:
            print(f"  - {line}")
        return 1
    print("OK: public tree has no forbidden identifiers.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
