# Setup M4 — Terapia + Google Drive

## OAuth scopes

O token Google precisa incluir, além do Gmail:

- `https://www.googleapis.com/auth/gmail.readonly` ou `gmail.modify` (já usado pelo job de e-mail)
- `https://www.googleapis.com/auth/drive.file`

Refaça o consentimento OAuth (Desktop app) e atualize o secret `GOOGLE_TOKEN_JSON` no GitHub / `.env`.

Este job **só lê** Gmail (não arquiva, não marca lido, não envia).

## Pasta raiz no Drive

1. Crie (ou use) a pasta **Thainara** no Drive.
2. Abra a pasta e copie o id da URL (`.../folders/ID`).
3. Defina:
   - local: `DRIVE_TERAPIA_ROOT_ID=ID` no `.env`
   - Actions: secret `DRIVE_TERAPIA_ROOT_ID`

Estrutura gerada: `Thainara/AAAA/MM/Thainara AAAA-MM.pdf`.

## Rodar

- Dry-run: `python jobs/terapia/run.py`
- Produção: workflow `.github/workflows/terapia.yml` (dia 1 ~09:00 BRT) ou `workflow_dispatch`.

Telegram: notifica só se salvou PDF novo ou se o job falhou.

## Comprovantes

Matching automático de Pix Nubank fica fora do M4. Coloque comprovantes manualmente na pasta do mês se precisar.
