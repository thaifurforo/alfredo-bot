# alfredo-bot-config (private)

Personal YAML for Alfredo. Never make this repository public.

```text
config/financas.yaml
config/terapia.yaml
```

Copy from the public repo `config/examples/`, then set `ALFREDO_CONFIG_ROOT` to this clone. On GitHub Actions, store `PRIVATE_CONFIG_REPO` + `PRIVATE_CONFIG_PAT` on **alfredo-bot**.

Secrets (tokens, OAuth JSON, PDF passwords) stay in GitHub Secrets / `.env`, not in these files.
