# Personalization

The public repository ships **examples**, not your budget, names, or Drive folders.

## Layout of a private config repo (`alfredo-bot-config`)

```text
alfredo-bot-config/
  config/
    financas.yaml
    terapia.yaml
  patterns/          # optional overrides
  data/              # optional Splitwise CSV
  README.md
```

Start from [`config/examples/`](../config/examples/).

## How Alfredo finds YAML

1. Explicit `config_path` on the job context (tests)
2. `$ALFREDO_CONFIG_ROOT/config/<name>.yaml`
3. `config/local/<name>.yaml` (gitignored)
4. `config/examples/<name>.yaml`

Local: put this in the app `.env` (gitignored):

```text
ALFREDO_CONFIG_ROOT=C:\path\to\alfredo-bot-config
```

`alfredo.config_paths` loads that `.env`. You can still export the variable in the shell; it wins over `.env`.

Or copy YAML into `config/local/` (no env var).

## GitHub Actions

Set repository secrets:

- `PRIVATE_CONFIG_REPO` — e.g. `OWNER/alfredo-bot-config`
- `PRIVATE_CONFIG_PAT` — PAT (or fine-grained token) that can read that repo

Job workflows check out the private repo into `private-config/` and set `ALFREDO_CONFIG_ROOT`. Without the PAT, jobs use `config/examples/` (fine for CI smoke; not your real numbers).

Keep tokens (`TELEGRAM_*`, `GOOGLE_*`, `BRADESCARD_PDF_PASSWORD`, `CLOUDFLARE_*`, `DRIVE_TERAPIA_ROOT_ID`) as **GitHub secrets**, not in the config YAML.
