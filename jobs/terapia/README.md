# Job `terapia`

Baixa NFS-e (ex.: Contabilizei) e grava PDFs no Google Drive em `<root>/<YYYY>/<MM>/`.

## Setup

1. Siga [docs/operations/terapia-drive.md](../../docs/operations/terapia-drive.md).
2. Dry-run: `python jobs/terapia/run.py`
3. Cron: `.github/workflows/terapia.yml` (dia 1).

## Regras

- Gmail **somente leitura** neste job.
- Nunca sobrescreve nem apaga arquivos no Drive.
- Nome do PDF vem de `pdf_filename` / `beneficiary_name` no YAML.
