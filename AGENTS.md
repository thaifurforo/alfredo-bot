# AGENTS.md

Mapa para agentes. Leia `.catalog/` antes de implementar. Não duplique decisões técnicas fora do catálogo.

## Harness Config

- Projeto: **Alfredo** (repo público `thaifurforo/alfredo-bot`)
- Tracking: `local` → docs em `.milestones/`
- Release: `none`
- Hierarquia: epic > user-story > task
- Skills: `superpowers: true`, `context7: true`

## Onde está o quê

| Tema | Arquivo |
|------|---------|
| PRD (negócio) | `.milestones/mvp/prd.md` |
| Arquitetura | `.catalog/architecture.md` |
| Domínio | `.catalog/domain.md` |
| Dados / estado | `.catalog/data.md` |
| Stack | `.catalog/stack.md` |
| Features (M1–M7) | `.catalog/features.md` |
| Convenções | `.catalog/conventions.md` |
| Riscos | `.catalog/concerns.md` |
| Entregas MVP | `.milestones/mvp/` |
| Prep. público | `.milestones/open-source-prep/` |
| Operação | `docs/operations/` |
| Personalização | `docs/personalization.md` |
| Config exemplo | `config/examples/` |

## Comandos

```text
pip install -e ".[dev]"
alfredo-doctor
alfredo-smoke
pytest tests/ -q
python -m alfredo
python scripts/check_public_tree.py
```

Leak check: CI usa o secret `PUBLIC_TREE_FORBIDDEN`. Localmente, exporte a mesma variável ou deixe unset (skip fora do CI).

Config pessoal: `ALFREDO_CONFIG_ROOT` ou `config/local/` — ver `docs/personalization.md`.
