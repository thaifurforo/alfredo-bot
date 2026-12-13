# Job `financas` (M5)

Deterministic finance panel from YAML config + Nubank / Itaú / Bradescard / Mercado Pago + Splitwise CSV dedupe (Gmail readonly).

## Setup

1. Follow [docs/setup-m5-financas.md](../../docs/setup-m5-financas.md).
2. Adjust amounts in [config/financas.yaml](../../config/financas.yaml).
3. Set `FINANCAS_PANEL_URL` to the Access-protected Pages URL.
4. Gmail token must allow readonly search (same token as terapia is fine if scopes include gmail.readonly / gmail.modify).

## Local dry-run with fixture

```bash
python -c "from pathlib import Path; import importlib.util; from thai_bot.jobs.base import JobContext
spec=importlib.util.spec_from_file_location('f', Path('jobs/financas/run.py')); m=__import__('importlib').util.module_from_spec(spec); spec.loader.exec_module(m)
text=Path('fixtures/financas/nubank_fatura_sample.txt').read_text(encoding='utf-8')
print(m.run(JobContext(dry_run=False, config={'fatura_text': text, 'year': 2025, 'month': 11, 'skip_notify': True})).summary)"
```

## Guards

- Never mutates Gmail.
- Does not create a second finance site — always writes `sites/financas/`.
