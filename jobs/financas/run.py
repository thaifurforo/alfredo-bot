from __future__ import annotations

import calendar
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from thai_bot.financas_config import load_financas_config
from thai_bot.financas_panel import build_month_snapshot, month_bounds_today, write_panel
from thai_bot.financas_sources import collect_financas_transactions, load_splitwise_expenses
from thai_bot.gmail_client import build_gmail_service, get_message_body_html, search_messages
from thai_bot.jobs.base import JobContext, JobResult
from thai_bot.splitwise_import import apply_splitwise_dedupe

# Hard guard: this job is Gmail readonly — never archive/trash/label/send/mark-read.


def run(ctx: JobContext) -> JobResult:
    config_path = ctx.config.get("config_path")
    cfg = load_financas_config(Path(config_path) if config_path else None)

    today = ctx.config.get("today") or date.today()
    mode = str(ctx.config.get("mode") or "fechamento")
    if mode == "conferencia" and not ctx.config.get("force") and not _is_last_day(today):
        return JobResult(
            ok=True,
            summary=f"financas conferencia: skip (hoje {today.isoformat()} não é último dia)",
            exceptions=[],
        )

    year = int(ctx.config.get("year") or 0) or None
    month = int(ctx.config.get("month") or 0) or None
    if year is None or month is None:
        year, month = month_bounds_today(today)

    texts = dict(ctx.config.get("texts") or {})
    # Back-compat: single fatura_text = nubank
    if ctx.config.get("fatura_text") is not None and "nubank" not in texts:
        texts["nubank"] = ctx.config.get("fatura_text") or ""

    if not ctx.config.get("skip_gmail"):
        gmail = ctx.config.get("gmail")
        if gmail is None and "nubank" not in texts:
            gmail = _LiveGmail()
        if gmail is not None:
            texts.setdefault("nubank", _gmail_blob(gmail, cfg.nubank.gmail_query))
            if cfg.itau.enabled and "itau" not in texts:
                texts["itau"] = _gmail_blob(gmail, cfg.itau.gmail_query)
            if cfg.mercado_pago.enabled and "mercado_pago" not in texts:
                texts["mercado_pago"] = _gmail_blob(gmail, cfg.mercado_pago.gmail_query)
            if cfg.bradescard.enabled and "bradescard" not in texts:
                # Body text fallback; PDF bytes via ctx.config["pdfs"]
                texts["bradescard"] = _gmail_blob(gmail, cfg.bradescard.gmail_query)

    pdfs = dict(ctx.config.get("pdfs") or {})
    txs, source_errors = collect_financas_transactions(
        cfg=cfg,
        year=year,
        texts=texts,
        pdfs=pdfs,
        bradescard_password=ctx.config.get("bradescard_password"),
    )

    snapshot = build_month_snapshot(cfg, txs, year=year, month=month)
    snapshot["duvidas"] = list(snapshot.get("duvidas") or []) + source_errors
    snapshot["mode"] = mode

    sw_text = ctx.config.get("splitwise_text")
    sw_path = ctx.config.get("splitwise_path")
    expenses = load_splitwise_expenses(
        cfg,
        text=sw_text,
        path=Path(sw_path) if sw_path else None,
    )
    if expenses:
        snapshot = apply_splitwise_dedupe(snapshot, expenses)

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
    exceptions_root = ctx.config.get("exceptions_root")
    if not dry_run:
        write_panel(
            snapshot,
            html_path,
            state_path,
            exceptions_dir,
            exceptions_root=Path(exceptions_root) if exceptions_root else None,
        )

    n_duvidas = len(snapshot.get("duvidas") or [])
    n_gastos = len(snapshot.get("gastos") or [])
    sources = ",".join(snapshot.get("sources") or []) or "none"
    a_receber = snapshot.get("a_receber_marcos", 0)
    summary = (
        f"financas {mode} {month:02d}/{year}: "
        f"{n_gastos} gastos · fontes {sources} · "
        f"a receber R$ {a_receber:.2f} · {n_duvidas} dúvidas"
    )
    if not txs:
        summary = (
            f"financas {mode} {month:02d}/{year}: 0 faturas · painel config-only · "
            f"{n_duvidas} dúvidas"
        )

    return JobResult(
        ok=True,
        summary=summary,
        exceptions=list(snapshot.get("duvidas") or []),
    )


def _is_last_day(d: date) -> bool:
    last = calendar.monthrange(d.year, d.month)[1]
    return d.day == last


def _gmail_blob(gmail, query: str) -> str:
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
    mode = "conferencia" if "--conferencia" in sys.argv else "fechamento"
    result = run(
        JobContext(
            dry_run="--dry-run" in sys.argv,
            config={"mode": mode},
        )
    )
    print(result.summary)
    raise SystemExit(0 if result.ok else 1)
