# PRD: MVP

**Data:** 2026-12-12
**Status:** Aprovado (sanitizado)

## Visao geral

Alfredo e um mordomo de gestao pessoal: Telegram no celular, LLM so no PC (Ollama), e rotinas deterministas na nuvem (GitHub Actions) com paineis privados (Cloudflare Access).

## In scope

- Canal Telegram (comandos + conversa local)
- Jobs: email, terapia (NFS-e), financas
- Regras YAML, fila de excecoes, skill de novos jobs
- Config pessoal fora do repositorio publico

## Out of scope

- Agenda/calendario, PWA, Open Banking, LLM publica, GitHub Pages como host de paineis

## Privacidade

- Sem secrets no git publico
- Sem corpos de e-mail ou senhas em logs
- LLM apenas local
