# Extra finance sources

Builds on [financas.md](financas.md). Same panel.

| Source | Input |
|--------|--------|
| Nubank | Gmail fatura text |
| Itaú | Gmail query |
| Bradescard | Gmail PDF; password only in `BRADESCARD_PDF_PASSWORD` |
| Mercado Pago | Gmail |
| Splitwise | CSV at `splitwise.export_path` (never commit the real export) |

Items already in Splitwise reduce partner “a receber” (date ±2 days + amount).
