from __future__ import annotations

import os
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]


def _load_dotenv() -> None:
    try:
        from dotenv import load_dotenv
    except ImportError:
        return
    load_dotenv(REPO_ROOT / ".env")


def config_root() -> Path | None:
    _load_dotenv()
    raw = (os.environ.get("ALFREDO_CONFIG_ROOT") or "").strip()
    return Path(raw) if raw else None


def resolve_config_file(name: str, explicit: Path | str | None = None) -> Path:
    """Pick the first existing YAML for a config basename (e.g. financas.yaml).

    Order: explicit path → ALFREDO_CONFIG_ROOT/config/<name> →
    config/local/<name> → config/examples/<name>.
    """
    if explicit is not None:
        return Path(explicit)
    candidates: list[Path] = []
    root = config_root()
    if root is not None:
        candidates.append(root / "config" / name)
    candidates.append(REPO_ROOT / "config" / "local" / name)
    candidates.append(REPO_ROOT / "config" / "examples" / name)
    for path in candidates:
        if path.is_file():
            return path
    return candidates[-1]


def resolve_patterns_file(name: str, explicit: Path | str | None = None) -> Path:
    """Resolve patterns/<name> (for example email.yaml).

    Order: explicit path → ALFREDO_CONFIG_ROOT/patterns/<name> →
    config/local/patterns/<name> → jobs/<stem>/patterns.yaml.
    """
    if explicit is not None:
        return Path(explicit)
    stem = Path(name).stem
    candidates: list[Path] = []
    root = config_root()
    if root is not None:
        candidates.append(root / "patterns" / name)
    candidates.append(REPO_ROOT / "config" / "local" / "patterns" / name)
    candidates.append(REPO_ROOT / "jobs" / stem / "patterns.yaml")
    for path in candidates:
        if path.is_file():
            return path
    return candidates[-1]
