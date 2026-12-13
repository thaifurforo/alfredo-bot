import os
from pathlib import Path

from alfredo.config_paths import resolve_config_file, resolve_patterns_file

ROOT = Path(__file__).resolve().parents[1]


def test_resolve_prefers_examples_when_no_overlay(monkeypatch):
    monkeypatch.setenv("ALFREDO_CONFIG_ROOT", "")
    path = resolve_config_file("financas.yaml")
    assert path == ROOT / "config" / "examples" / "financas.yaml"
    assert path.is_file()


def test_resolve_prefers_env_root(tmp_path, monkeypatch):
    cfg = tmp_path / "config"
    cfg.mkdir()
    target = cfg / "financas.yaml"
    target.write_text("income:\n  salary_liquido: 1\n", encoding="utf-8")
    monkeypatch.setenv("ALFREDO_CONFIG_ROOT", str(tmp_path))
    assert resolve_config_file("financas.yaml") == target


def test_resolve_explicit_wins(tmp_path, monkeypatch):
    monkeypatch.delenv("ALFREDO_CONFIG_ROOT", raising=False)
    explicit = tmp_path / "custom.yaml"
    explicit.write_text("x: 1\n", encoding="utf-8")
    assert resolve_config_file("financas.yaml", explicit) == explicit


def test_resolve_patterns_prefers_private_then_job_example(tmp_path, monkeypatch):
    monkeypatch.setenv("ALFREDO_CONFIG_ROOT", "")
    assert resolve_patterns_file("email.yaml") == ROOT / "jobs" / "email" / "patterns.yaml"
    patterns = tmp_path / "patterns"
    patterns.mkdir()
    target = patterns / "email.yaml"
    target.write_text("- kind: skip\n  reason: x\n", encoding="utf-8")
    monkeypatch.setenv("ALFREDO_CONFIG_ROOT", str(tmp_path))
    assert resolve_patterns_file("email.yaml") == target
