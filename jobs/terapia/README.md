# Job `terapia`

Baixa NFS-e da Contabilizei e grava PDFs no Google Drive em `Thainara/AAAA/MM`.

## Setup

1. Siga `docs/setup-m4-terapia-drive.md` (OAuth com Drive + Gmail, `DRIVE_TERAPIA_ROOT_ID`).
2. Dry-run: `python jobs/terapia/run.py`
3. Cron: `.github/workflows/terapia.yml` (dia 1 ~09:00 BRT).

## Regras

- Gmail **somente leitura** neste job.
- Nunca sobrescreve nem apaga arquivos no Drive.
- Valida valor em múltiplos de R$ 150.
- Matching automático de comprovantes Pix fica para depois do M4.
