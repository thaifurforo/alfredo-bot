# Contributing

- Read `AGENTS.md` and `.catalog/` first.
- New cloud jobs: `.cursor/skills/alfredo-new-job/` and `jobs/_template/`.
- Tests: pytest + fixtures only. No real mail, PDFs, or exports.
- Do not commit `.env`, OAuth JSON, or `config/local/`.
- `python scripts/check_public_tree.py` must stay green. CI injects terms via the `PUBLIC_TREE_FORBIDDEN` secret; locally you may export the same env var or skip (unset skips outside CI).

- User-facing Telegram strings: short PT-BR.
