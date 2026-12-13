# Conventions

- Jobs: `run(ctx: JobContext) -> JobResult`; no LLM in `run()`.
- Load config with `alfredo.config_paths.resolve_config_file`.
- User-facing Telegram copy: short PT-BR.
- Logs in Actions: no passwords, no full email bodies, no raw money dumps.
- New jobs: skill `.cursor/skills/alfredo-new-job/` and `jobs/_template/`.
- Public tree: no personal names, card last-4s, or `ALFREDO_CONFIG_ROOT` contents.
- Tests use `config/examples/` and `fixtures/` (synthetic).
