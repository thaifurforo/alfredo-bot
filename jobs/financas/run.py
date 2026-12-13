from __future__ import annotations

import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from thai_bot.financas_config import load_financas_config
from thai_bot.financas_panel import build_month_snapshot, month_bounds_today, write_panel
from thai_bot.gmail_client import build_gmail_service, get_message_body_html, search_messages
from thai_bot.jobs.base import JobContext, JobResult
from thai_bot.nubank_fatura import parse_nubank_fatura_text

# Hard guard: this job is Gmail readonly — never archive/trash/label/send/mark-read.

_JOB_DIR = Path(__file__).resolve().parent


def run(ctx: JobContext) -> JobResult:
    config_path = ctx.config.get("config_path")
    cfg = load_financas_config(Path(config_path) if config_path else None)

    year = int(ctx.config.get("year") or 0) or None
    month = int(ctx.config.get("month") or 0) or None
    if year is None or month is None:
        today = ctx.config.get("today") or date.today()
        year, month = month_bounds_today(today)

    fatura_text = ctx.config.get("fatura_text")
    if fatura_text is None:
        fatura_text = _load_fatura_from_gmail(ctx, cfg.nubank.gmail_query)

    txs = parse_nubank_fatura_text(fatura_text or "", default_year=year)
    snapshot = build_month_snapshot(cfg, txs, year=year, month=month)

    html_path = Path(
        ctx.config.get("html_path") or ROOT / "sites" / "financas" / "index.html"
    )
    state_path = Path(
        ctx.config.get("state_path") or ROOT / "data" / "financas" / "state.json"
    )
    exceptions_dir = Path(
        ctx.config.get("exceptions_dir")
        or ROOT / "data" / "financas" / "exceptions"
    )

    dry_run = ctx.dry_run or bool(ctx.config.get("dry_run"))
    if not dry_run:
        write_panel(snapshot, html_path, state_path, exceptions_dir)

    n_duvidas = len(snapshot.get("duvidas") or [])
    n_gastos = len(snapshot.get("gastos") or [])
    if not (fatura_text or "").strip():
        summary = (
            f"financas {month:02d}/{year}: 0 faturas · painel config-only · "
            f"{n_duvidas} dúvidas"
        )
    else:
        summary = (
            f"financas {month:02d}/{year}: "
            f"{n_gastos} gastos · R$ {snapshot['variable_total']:.2f} var · "
            f"{n_duvidas} dúvidas"
        )

    return JobResult(
        ok=True,
        summary=summary,
        exceptions=list(snapshot.get("duvidas") or []),
    )


def _load_fatura_from_gmail(ctx: JobContext, query: str) -> str:
    gmail = ctx.config.get("gmail")
    if gmail is None and ctx.config.get("skip_gmail"):
        return ""
    if gmail is None:
        gmail = _LiveGmail()
    chunks: list[str] = []
    for msg in gmail.search_messages(query):
        body = gmail.get_message_body_html(msg.id)
        chunks.append(body or getattr(msg, "snippet", "") or "")
    return "\n".join(chunks)


class _LiveGmail:
    def __init__(self) -> None:
        self._service = build_gmail_service()

    def search_messages(self, query: str):
        return search_messages(self._service, query)

    def get_message_body_html(self, msg_id: str) -> str:
        return get_message_body_html(self._service, msg_id)


if __name__ == "__main__":
    result = run(JobContext(dry_run="--dry-run" in sys.argv))
    print(result.summary)
    raise SystemExit(0 if result.ok else 1)
