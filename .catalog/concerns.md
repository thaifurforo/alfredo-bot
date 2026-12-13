# Concerns

| Risk | Level | Mitigation |
|------|-------|------------|
| Personal data in git history | High | Public tree scan in CI; consider a fresh repo or history rewrite before going public |
| Config YAML committed by mistake | High | Examples only in public; private repo + `config/local/` gitignored |
| Panel URL without Access | High | Docs insist Access before first Pages deploy |
| Actions logs leaking mail/money | Medium | Job summaries are short; no HTML bodies |
| Bradescard PDF password | Medium | Secret/env only; delete PDF after parse |
| GitHub rename of the old repo slug | Low | GitHub redirects; update remotes and secrets |
