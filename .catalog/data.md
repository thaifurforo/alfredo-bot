# Data

| Location | What | Public repo? |
|----------|------|----------------|
| `.env` / GitHub secrets | Tokens, OAuth JSON, PDF passwords, chat ids | Never |
| Private config repo | YAML amounts, partner rules, Gmail queries, filenames | Never |
| `config/examples/` | Fictional YAML | Yes |
| `config/local/` | Local overlay (gitignored) | No |
| `data/<job>/` | Derived state (summary counters, panel snapshot) | Prefer gitignore; keep `.gitkeep` |
| `data/exceptions/` | Sanitized exception JSON | `.gitkeep` only |
| SQLite (local, future) | Orchestrator state on the PC | No |
| Actions artifacts | Temporary dumps, ≤7 days | Ephemeral |

Do not commit Splitwise exports, real invoices, or `state.json` with personal totals.
