from __future__ import annotations

import os
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from alfredo.drive_client import (
    FakeDrive,
    LiveDrive,
    build_drive_service,
    ensure_year_month,
    upload_bytes,
)
from alfredo.gmail_client import (
    build_gmail_service,
    extract_notaprint_urls,
    get_message_body_html,
    search_messages,
)
from alfredo.job_exceptions import persist_job_exceptions
from alfredo.jobs.base import JobContext, JobResult
from alfredo.config_paths import resolve_config_file
from alfredo.nfse import parse_atendimento_competencias, to_pdf_url, validate_amount

# Hard guard: this job is Gmail readonly — never archive/trash/label/send/mark-read.

_JOB_DIR = Path(__file__).resolve().parent
_AMOUNT_RE = re.compile(
    r"(?:R\$|Valor)\s*([0-9]+(?:[.,][0-9]{2})?)",
    re.IGNORECASE,
)


def run(ctx: JobContext) -> JobResult:
    config = _load_config(ctx)
    root_id = str(
        ctx.config.get("drive_root_id")
        or os.environ.get("DRIVE_TERAPIA_ROOT_ID", "")
    ).strip()
    if not root_id and not ctx.config.get("drive"):
        return JobResult(
            ok=False,
            summary="terapia: defina DRIVE_TERAPIA_ROOT_ID",
            exceptions=[{"error": "missing_drive_root"}],
        )

    gmail = ctx.config.get("gmail") or _LiveGmail()
    drive = ctx.config.get("drive") or LiveDrive(build_drive_service())
    download = ctx.config.get("download") or _http_download
    extract_text = ctx.config.get("extract_text") or (lambda data: data.decode("utf-8", errors="replace"))
    dry_run = ctx.dry_run or bool(ctx.config.get("dry_run"))

    lookback = int(config.get("lookback_days", 60))
    from_addr = config.get("from_addr", "naoresponda@contabilizei.com.br")
    price = float(config.get("session_price_reais", 150.0))
    query = f"from:{from_addr} newer_than:{lookback}d"

    saved = 0
    skipped = 0
    errors: list[dict] = []

    for msg in gmail.search_messages(query):
        try:
            body = gmail.get_message_body_html(msg.id)
            urls = extract_notaprint_urls(body)
            if not urls:
                continue
            pdf_url = to_pdf_url(urls[0])
            pdf_bytes = download(pdf_url)
            text = extract_text(pdf_bytes)
            months = parse_atendimento_competencias(text)
            if not months:
                # Fall back to email body if PDF text unavailable
                months = parse_atendimento_competencias(body)
            amount = _parse_amount(text) or _parse_amount(body)
            if amount is not None and not validate_amount(amount, len(months) or None, price):
                errors.append(
                    {
                        "message_id": msg.id,
                        "error": "amount_mismatch",
                        "amount": amount,
                        "months": months,
                    }
                )
            if not months:
                errors.append({"message_id": msg.id, "error": "no_competencia"})
                continue
            for year, month in months:
                name = _pdf_filename(config, year, month)
                if dry_run:
                    skipped += 1
                    continue
                folder = ensure_year_month(drive, root_id, year, month)
                file_id = upload_bytes(
                    drive, folder, name, pdf_bytes, "application/pdf"
                )
                if file_id is None:
                    skipped += 1
                else:
                    saved += 1
        except Exception as exc:  # noqa: BLE001 — collect per-message errors
            errors.append({"message_id": getattr(msg, "id", ""), "error": str(exc)})

    summary = f"terapia: {saved} salvos, {skipped} pulados, {len(errors)} erros"
    result = JobResult(ok=len(errors) == 0 or saved > 0, summary=summary, exceptions=errors)
    root = ctx.config.get("exceptions_root")
    persist_job_exceptions(
        "terapia",
        result,
        dry_run=dry_run,
        root=Path(root) if root else None,
    )
    return result


def _pdf_filename(config: dict, year: int, month: int) -> str:
    beneficiary = str(config.get("beneficiary_name") or "Notes")
    template = str(
        config.get("pdf_filename") or "{beneficiary} {year:04d}-{month:02d}.pdf"
    )
    return template.format(beneficiary=beneficiary, year=year, month=month)


def _load_config(ctx: JobContext) -> dict:
    explicit = ctx.config.get("config_path")
    path = resolve_config_file("terapia.yaml", explicit)
    if path.is_file():
        data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
        if isinstance(data, dict):
            return data
    return {}


def _parse_amount(text: str) -> float | None:
    match = _AMOUNT_RE.search(text or "")
    if not match:
        return None
    raw = match.group(1).replace(".", "").replace(",", ".")
    try:
        return float(raw)
    except ValueError:
        return None


def _http_download(url: str) -> bytes:
    import httpx

    response = httpx.get(url, follow_redirects=True, timeout=60.0, trust_env=False)
    response.raise_for_status()
    return response.content


class _LiveGmail:
    def __init__(self):
        self._service = build_gmail_service()

    def search_messages(self, query: str):
        return search_messages(self._service, query)

    def get_message_body_html(self, msg_id: str) -> str:
        return get_message_body_html(self._service, msg_id)


if __name__ == "__main__":
    print(run(JobContext(dry_run=True, config={})).summary)
