# Architecture

Alfredo is a two-plane personal butler: a **local** Telegram + Ollama process on the owner’s PC, and **deterministic GitHub Actions jobs** that run while the PC is off.

```text
Phone (Telegram + Cloudflare Access)
        |                    |
        v                    v
PC (bot + Ollama)            GitHub Actions (jobs)
        ^                      |
        |                      +--> Cloudflare Pages (private panels)
        +-- exceptions queue <-+
        +-- YAML rule promotion
```

| Plane | When | Role |
|-------|------|------|
| Local | PC on | Telegram, chat→tools, Ollama, review `data/exceptions/` |
| Cloud | Cron / dispatch | Jobs without LLM: email, finances, invoices; Telegram notify; publish panels |
| Edge | Always | HTML panels behind Cloudflare Access |
| Dev | On demand | Cursor / tests; never production data |

## Job contract

Each job lives under `jobs/<name>/` with `run(ctx) -> JobResult`, optional `patterns.yaml`, a workflow, tests, and fixtures. `run()` must not call an LLM.

Ambiguous items go to `data/exceptions/<job>/` (minimal metadata, no full bodies, no passwords).

## ADRs

1. **Local LLM only** — no public LLM APIs; Ollama on the PC.
2. **Deterministic cloud** — Actions never call Ollama.
3. **Private panels** — Cloudflare Pages + Access, not GitHub Pages.
4. **Personal config out of the public tree** — `ALFREDO_CONFIG_ROOT` / private repo / `config/local/`.
