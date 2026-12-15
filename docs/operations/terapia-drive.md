# Terapia / NFS-e → Drive

Job `jobs/terapia` searches Gmail for invoices, downloads the official PDF, and uploads to Drive.

1. Create a Drive root folder; put its id in `DRIVE_TERAPIA_ROOT_ID`.
2. OAuth token must include Drive scope (`https://www.googleapis.com/auth/drive`) plus Gmail. Remint `GOOGLE_TOKEN_JSON` if Drive was not granted.
3. In private `config/terapia.yaml` set `from_addr`, `session_price_reais`, `beneficiary_name`, and `pdf_filename`.
4. Dispatch `.github/workflows/terapia.yml` (cron on day 1).

Layout: `<root>/<YYYY>/<MM>/<filename>`.
