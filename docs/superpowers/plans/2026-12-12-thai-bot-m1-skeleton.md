# Thai-bot M1 Skeleton Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Entregar o esqueleto utilizável do thai-bot: pacote Python, template de job, bot Telegram que responde `/ping`, e verificação de Ollama local (`/ollama`).

**Architecture:** Um pacote `thai_bot` com CLI/`__main__` que sobe o orquestrador Telegram. Jobs vivem em `jobs/` com contrato `run(ctx) -> JobResult`. M1 não integra Gmail, Cloudflare nem crons — só prova canal local + LLM hello + fábrica de jobs vazia.

**Tech Stack:** Python 3.12+, `uv` ou `pip` + `pyproject.toml`, `python-telegram-bot` (v21+), `httpx` para Ollama REST, `pytest`, YAML via `PyYAML`.

**Spec:** [docs/superpowers/specs/2026-03-12-thai-bot-design.md](../specs/2026-03-12-thai-bot-design.md) — marco **M1** apenas.

## Global Constraints

- Nenhuma chamada a LLM pública (OpenAI, Grok API, Anthropic, etc.).
- Sem despesa extra: só ferramentas locais + secrets gratuitos (Telegram token).
- Respostas do bot em português do Brasil, curtas; listas numeradas (sem widgets).
- Não criar workflows de finanças/e-mail/terapia neste marco.
- Não editar o arquivo de plan do Cursor em `.cursor/plans/`.

---

## File map (M1)

| Path | Responsibility |
|------|----------------|
| `pyproject.toml` | Projeto, deps, pytest entry |
| `README.md` | Já existe; expandir setup M1 |
| `harness.config.yaml` | Tracking local + release none (M0 residual) |
| `src/thai_bot/__init__.py` | Versão do pacote |
| `src/thai_bot/__main__.py` | `python -m thai_bot` |
| `src/thai_bot/config.py` | Env: `TELEGRAM_BOT_TOKEN`, `OLLAMA_BASE_URL`, `OLLAMA_MODEL` |
| `src/thai_bot/ollama_client.py` | `ping_ollama()` / `generate_hello()` |
| `src/thai_bot/telegram_app.py` | Handlers `/start`, `/ping`, `/ollama` |
| `src/thai_bot/jobs/base.py` | `JobContext`, `JobResult`, protocolo `run` |
| `jobs/_template/run.py` | Exemplo determinístico `echo` |
| `jobs/_template/patterns.yaml` | Placeholder de regras |
| `jobs/_template/README.md` | Como copiar o template |
| `tests/test_ollama_client.py` | Testes com httpx mock |
| `tests/test_job_template.py` | Template `run()` |
| `tests/test_config.py` | Leitura de env |
| `.env.example` | Variáveis sem segredos |
| `.gitignore` | `.env`, `__pycache__`, `.venv`, etc. |

---

### Task 1: Project skeleton and harness config

**Files:**
- Create: `pyproject.toml`
- Create: `harness.config.yaml`
- Create: `.gitignore`
- Create: `.env.example`
- Create: `src/thai_bot/__init__.py`
- Modify: `README.md`

**Interfaces:**
- Consumes: nothing
- Produces: installable package name `thai-bot` / import `thai_bot`; version `0.1.0`

- [ ] **Step 1: Write `pyproject.toml`**

```toml
[project]
name = "thai-bot"
version = "0.1.0"
description = "Assistente local (Ollama) + jobs determinísticos"
readme = "README.md"
requires-python = ">=3.12"
dependencies = [
  "python-telegram-bot>=21.0",
  "httpx>=0.27",
  "pyyaml>=6.0",
]

[project.optional-dependencies]
dev = ["pytest>=8.0", "pytest-asyncio>=0.23"]

[project.scripts]
thai-bot = "thai_bot.__main__:main"

[build-system]
requires = ["setuptools>=68"]
build-backend = "setuptools.build_meta"

[tool.setuptools.packages.find]
where = ["src"]

[tool.pytest.ini_options]
asyncio_mode = "auto"
testpaths = ["tests"]
```

- [ ] **Step 2: Write `harness.config.yaml`**

```yaml
project_tracking:
  tool: local
release_management:
  strategy: none
```

- [ ] **Step 3: Write `.gitignore` and `.env.example`**

`.gitignore`:

```gitignore
.env
.venv/
__pycache__/
*.py[cod]
.pytest_cache/
.mypy_cache/
dist/
*.egg-info/
data/
```

`.env.example`:

```env
TELEGRAM_BOT_TOKEN=
OLLAMA_BASE_URL=http://127.0.0.1:11434
OLLAMA_MODEL=llama3.2
```

- [ ] **Step 4: Package init + README setup section**

`src/thai_bot/__init__.py`:

```python
__version__ = "0.1.0"
```

Append to `README.md`:

```markdown
## Setup (M1)

1. Python 3.12+
2. `python -m venv .venv` e ative o venv
3. `pip install -e ".[dev]"`
4. Copie `.env.example` → `.env` e preencha `TELEGRAM_BOT_TOKEN`
5. Instale [Ollama](https://ollama.com), puxe um modelo (`ollama pull llama3.2`)
6. `python -m thai_bot`
```

- [ ] **Step 5: Install and sanity-check**

Run:

```bash
python -m venv .venv
source .venv/Scripts/activate  # Git Bash on Windows
pip install -e ".[dev]"
python -c "import thai_bot; print(thai_bot.__version__)"
```

Expected: `0.1.0`

- [ ] **Step 6: Commit**

```bash
git add pyproject.toml harness.config.yaml .gitignore .env.example src/thai_bot/__init__.py README.md
git commit -m "chore: scaffold thai-bot Python package and harness config"
```

---

### Task 2: Config loader

**Files:**
- Create: `src/thai_bot/config.py`
- Create: `tests/test_config.py`

**Interfaces:**
- Consumes: environment variables
- Produces: `Settings` dataclass with `telegram_bot_token: str`, `ollama_base_url: str`, `ollama_model: str`; `load_settings() -> Settings` raises `ValueError` if token missing

- [ ] **Step 1: Write failing tests**

```python
# tests/test_config.py
import os
import pytest
from thai_bot.config import load_settings


def test_load_settings_requires_token(monkeypatch):
    monkeypatch.delenv("TELEGRAM_BOT_TOKEN", raising=False)
    monkeypatch.setenv("OLLAMA_BASE_URL", "http://127.0.0.1:11434")
    monkeypatch.setenv("OLLAMA_MODEL", "llama3.2")
    with pytest.raises(ValueError, match="TELEGRAM_BOT_TOKEN"):
        load_settings()


def test_load_settings_ok(monkeypatch):
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "123:abc")
    monkeypatch.delenv("OLLAMA_BASE_URL", raising=False)
    monkeypatch.delenv("OLLAMA_MODEL", raising=False)
    s = load_settings()
    assert s.telegram_bot_token == "123:abc"
    assert s.ollama_base_url == "http://127.0.0.1:11434"
    assert s.ollama_model == "llama3.2"
```

- [ ] **Step 2: Run tests — expect fail**

Run: `pytest tests/test_config.py -v`  
Expected: FAIL (`ModuleNotFoundError` or import error for `thai_bot.config`)

- [ ] **Step 3: Implement `config.py`**

```python
from __future__ import annotations

import os
from dataclasses import dataclass


@dataclass(frozen=True)
class Settings:
    telegram_bot_token: str
    ollama_base_url: str
    ollama_model: str


def load_settings() -> Settings:
    token = os.environ.get("TELEGRAM_BOT_TOKEN", "").strip()
    if not token:
        raise ValueError("TELEGRAM_BOT_TOKEN is required")
    return Settings(
        telegram_bot_token=token,
        ollama_base_url=os.environ.get(
            "OLLAMA_BASE_URL", "http://127.0.0.1:11434"
        ).rstrip("/"),
        ollama_model=os.environ.get("OLLAMA_MODEL", "llama3.2"),
    )
```

Optionally load `.env` in `__main__` later with a tiny parser or `python-dotenv`; for M1, document exporting env vars OR add `python-dotenv` dependency and call `load_dotenv()` inside `load_settings()`:

```python
# at top of load_settings, optional:
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass
```

If using dotenv, add `python-dotenv>=1.0` to `pyproject.toml` dependencies and reinstall.

- [ ] **Step 4: Run tests — expect pass**

Run: `pytest tests/test_config.py -v`  
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/thai_bot/config.py tests/test_config.py pyproject.toml
git commit -m "feat: add settings loader for Telegram and Ollama"
```

---

### Task 3: Job contract + `_template`

**Files:**
- Create: `src/thai_bot/jobs/__init__.py`
- Create: `src/thai_bot/jobs/base.py`
- Create: `jobs/_template/run.py`
- Create: `jobs/_template/patterns.yaml`
- Create: `jobs/_template/README.md`
- Create: `tests/test_job_template.py`

**Interfaces:**
- Consumes: nothing
- Produces:
  - `JobContext(dry_run: bool, config: dict)`
  - `JobResult(ok: bool, summary: str, exceptions: list[dict])`
  - `jobs/_template/run.py` → `def run(ctx: JobContext) -> JobResult`

- [ ] **Step 1: Write failing test**

```python
# tests/test_job_template.py
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "jobs" / "_template"))

from run import run  # noqa: E402
from thai_bot.jobs.base import JobContext


def test_template_run_echo():
    result = run(JobContext(dry_run=True, config={"message": "oi"}))
    assert result.ok is True
    assert "oi" in result.summary
    assert result.exceptions == []
```

- [ ] **Step 2: Run test — expect fail**

Run: `pytest tests/test_job_template.py -v`  
Expected: FAIL (missing modules)

- [ ] **Step 3: Implement base + template**

`src/thai_bot/jobs/base.py`:

```python
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class JobContext:
    dry_run: bool = False
    config: dict = field(default_factory=dict)


@dataclass
class JobResult:
    ok: bool
    summary: str
    exceptions: list[dict] = field(default_factory=list)
```

`src/thai_bot/jobs/__init__.py`: empty or export base types.

`jobs/_template/run.py`:

```python
from __future__ import annotations

import sys
from pathlib import Path

# Allow running without installing path hacks in production jobs later
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from thai_bot.jobs.base import JobContext, JobResult


def run(ctx: JobContext) -> JobResult:
    message = str(ctx.config.get("message", "hello"))
    prefix = "[dry-run] " if ctx.dry_run else ""
    return JobResult(ok=True, summary=f"{prefix}{message}", exceptions=[])


if __name__ == "__main__":
    print(run(JobContext(dry_run=True, config={"message": "template-ok"})).summary)
```

`jobs/_template/patterns.yaml`:

```yaml
rules: []
```

`jobs/_template/README.md`:

```markdown
# Job template

1. Copy this folder to `jobs/<nome>/`
2. Implement `run(ctx) -> JobResult` without calling any LLM
3. Add `tests/jobs/test_<nome>.py` and a workflow under `.github/workflows/` in a later milestone
```

- [ ] **Step 4: Run test — expect pass**

Run: `pytest tests/test_job_template.py -v`  
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/thai_bot/jobs jobs/_template tests/test_job_template.py
git commit -m "feat: add deterministic job contract and _template"
```

---

### Task 4: Ollama client

**Files:**
- Create: `src/thai_bot/ollama_client.py`
- Create: `tests/test_ollama_client.py`

**Interfaces:**
- Consumes: `Settings.ollama_base_url`, `Settings.ollama_model`
- Produces:
  - `async def check_ollama(base_url: str) -> bool` — GET `/api/tags`
  - `async def generate(base_url: str, model: str, prompt: str) -> str` — POST `/api/generate` with `stream: false`; return `response` field

- [ ] **Step 1: Write failing tests with httpx MockTransport**

```python
# tests/test_ollama_client.py
import httpx
import pytest
from thai_bot.ollama_client import check_ollama, generate


@pytest.mark.asyncio
async def test_check_ollama_ok():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/api/tags"
        return httpx.Response(200, json={"models": []})

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport, base_url="http://t") as client:
        assert await check_ollama("http://t", client=client) is True


@pytest.mark.asyncio
async def test_generate_returns_text():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/api/generate"
        return httpx.Response(200, json={"response": "olá"})

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport, base_url="http://t") as client:
        text = await generate("http://t", "llama3.2", "diga oi", client=client)
        assert text == "olá"
```

- [ ] **Step 2: Run tests — expect fail**

Run: `pytest tests/test_ollama_client.py -v`  
Expected: FAIL

- [ ] **Step 3: Implement client**

```python
from __future__ import annotations

import httpx


async def check_ollama(
    base_url: str, client: httpx.AsyncClient | None = None
) -> bool:
    owns = client is None
    client = client or httpx.AsyncClient(base_url=base_url, timeout=30.0)
    try:
        r = await client.get("/api/tags")
        return r.status_code == 200
    except httpx.HTTPError:
        return False
    finally:
        if owns:
            await client.aclose()


async def generate(
    base_url: str,
    model: str,
    prompt: str,
    client: httpx.AsyncClient | None = None,
) -> str:
    owns = client is None
    client = client or httpx.AsyncClient(base_url=base_url, timeout=120.0)
    try:
        r = await client.post(
            "/api/generate",
            json={"model": model, "prompt": prompt, "stream": False},
        )
        r.raise_for_status()
        return str(r.json().get("response", "")).strip()
    finally:
        if owns:
            await client.aclose()
```

- [ ] **Step 4: Run tests — expect pass**

Run: `pytest tests/test_ollama_client.py -v`  
Expected: PASS

- [ ] **Step 5: Commit**

```bash
git add src/thai_bot/ollama_client.py tests/test_ollama_client.py
git commit -m "feat: add Ollama HTTP client for local LLM hello"
```

---

### Task 5: Telegram app + `__main__`

**Files:**
- Create: `src/thai_bot/telegram_app.py`
- Create: `src/thai_bot/__main__.py`
- Create: `tests/test_telegram_handlers.py`

**Interfaces:**
- Consumes: `load_settings`, `check_ollama`, `generate`
- Produces: `build_application(settings) -> telegram.ext.Application`; handlers:
  - `/start` → texto de boas-vindas em PT-BR
  - `/ping` → `pong`
  - `/ollama` → se Ollama up, gera uma frase curta; senão mensagem de erro pedindo `ollama serve`

- [ ] **Step 1: Write unit test for ping handler logic**

Keep handlers thin; test a pure function:

```python
# tests/test_telegram_handlers.py
from thai_bot.telegram_app import ping_text, start_text


def test_ping_text():
    assert ping_text() == "pong"


def test_start_text_mentions_commands():
    text = start_text()
    assert "/ping" in text
    assert "/ollama" in text
```

- [ ] **Step 2: Run — expect fail**

Run: `pytest tests/test_telegram_handlers.py -v`  
Expected: FAIL

- [ ] **Step 3: Implement telegram app and main**

`src/thai_bot/telegram_app.py`:

```python
from __future__ import annotations

from telegram import Update
from telegram.ext import Application, CommandHandler, ContextTypes

from thai_bot.config import Settings
from thai_bot.ollama_client import check_ollama, generate


def start_text() -> str:
    return (
        "Olá, sou o thai-bot (M1).\n"
        "1. /ping — testa o bot\n"
        "2. /ollama — hello no LLM local"
    )


def ping_text() -> str:
    return "pong"


async def cmd_start(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if update.message:
        await update.message.reply_text(start_text())


async def cmd_ping(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    if update.message:
        await update.message.reply_text(ping_text())


async def cmd_ollama(update: Update, context: ContextTypes.DEFAULT_TYPE) -> None:
    settings: Settings = context.application.bot_data["settings"]
    if not update.message:
        return
    ok = await check_ollama(settings.ollama_base_url)
    if not ok:
        await update.message.reply_text(
            "Ollama inacessível. Suba com `ollama serve` e confira OLLAMA_BASE_URL."
        )
        return
    await update.message.chat.send_action("typing")
    text = await generate(
        settings.ollama_base_url,
        settings.ollama_model,
        "Responda em português do Brasil, uma frase curta: confirme que você está online.",
    )
    await update.message.reply_text(text or "(resposta vazia)")


def build_application(settings: Settings) -> Application:
    app = Application.builder().token(settings.telegram_bot_token).build()
    app.bot_data["settings"] = settings
    app.add_handler(CommandHandler("start", cmd_start))
    app.add_handler(CommandHandler("ping", cmd_ping))
    app.add_handler(CommandHandler("ollama", cmd_ollama))
    return app
```

`src/thai_bot/__main__.py`:

```python
from __future__ import annotations

from thai_bot.config import load_settings
from thai_bot.telegram_app import build_application


def main() -> None:
    settings = load_settings()
    app = build_application(settings)
    app.run_polling(allowed_updates=["message"])


if __name__ == "__main__":
    main()
```

- [ ] **Step 4: Run unit tests**

Run: `pytest tests/ -v`  
Expected: all PASS

- [ ] **Step 5: Manual smoke (human)**

1. Crie bot no `@BotFather`, coloque token no `.env`
2. `ollama pull llama3.2` (ou modelo compatível com a RX 7800 XT)
3. `python -m thai_bot`
4. No Telegram: `/ping` → `pong`; `/ollama` → frase do modelo

- [ ] **Step 6: Commit**

```bash
git add src/thai_bot/telegram_app.py src/thai_bot/__main__.py tests/test_telegram_handlers.py
git commit -m "feat: add Telegram bot with ping and Ollama hello"
```

---

### Task 6: M1 verification checklist

**Files:** none new (docs touch ok)

- [ ] **Step 1: Run full test suite**

Run: `pytest tests/ -v`  
Expected: PASS

- [ ] **Step 2: Confirm M1 success criteria**

1. `pip install -e ".[dev]"` funciona  
2. `/ping` responde no Telegram  
3. `/ollama` fala com modelo local (ou erro claro se Ollama down)  
4. `jobs/_template` documentado e testado  
5. Nenhuma integração Gmail/CF/Actions ainda (propositadamente)

- [ ] **Step 3: Final commit if README tweaks**

```bash
git add -A
git status
# commit only if there are doc fixes
```

---

## Plan self-review (M1)

| Spec M1 item | Task |
|--------------|------|
| Repo skeleton | Task 1 |
| `harness.config.yaml` | Task 1 |
| Template job | Task 3 |
| Telegram ping | Task 5 |
| Ollama hello | Tasks 4–5 |
| Sem Gmail/CF/crons | Respected (out of scope) |

No placeholders remaining. Types `JobContext` / `JobResult` / `Settings` consistent across tasks.

## After M1

Próximo plano separado: **M2** (Gmail OAuth + email mínimo + Cloudflare Access), via harness-tasks / writing-plans de novo — não expandir este arquivo.
