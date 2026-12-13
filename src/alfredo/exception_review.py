from __future__ import annotations

import re
from collections.abc import Awaitable, Callable
from typing import Any

import yaml

from alfredo.exceptions_queue import ExceptionItem

GenerateFn = Callable[[str], Awaitable[str]]


def review_prompt(item: ExceptionItem) -> str:
    payload_yaml = yaml.safe_dump(item.payload, allow_unicode=True, sort_keys=False)
    return (
        "Você revisa exceções do alfredo-bot (assistente pessoal). "
        "Responda em português do Brasil.\n"
        "Dado o item abaixo, sugira UMA regra determinística em YAML "
        "(para patterns/ ou config) que evite a mesma dúvida no próximo cron. "
        "Se não der para automatizar, diga o que a dona deve decidir.\n"
        "Formato da resposta:\n"
        "1) Uma frase de diagnóstico\n"
        "2) Bloco ```yaml ... ``` com a regra proposta (ou vazio se não houver)\n"
        "3) Uma frase de próximo passo\n\n"
        f"job: {item.job}\n"
        f"id: {item.id}\n"
        f"kind: {item.kind}\n"
        f"summary: {item.summary}\n"
        f"payload:\n{payload_yaml}"
    )


def parse_suggestion(text: str) -> dict[str, Any] | None:
    """Extract first fenced yaml block, if any."""
    m = re.search(r"```yaml\s*(.*?)\s*```", text, re.IGNORECASE | re.DOTALL)
    if not m:
        return None
    raw = m.group(1).strip()
    if not raw:
        return None
    try:
        data = yaml.safe_load(raw)
    except yaml.YAMLError:
        return None
    return data if isinstance(data, dict) else {"value": data}


async def suggest_rule(item: ExceptionItem, generate_fn: GenerateFn) -> str:
    prompt = review_prompt(item)
    reply = (await generate_fn(prompt)).strip()
    if not reply:
        return "Ollama não retornou sugestão. Confira o modelo."
    # Keep Telegram-friendly length
    if len(reply) > 3500:
        reply = reply[:3500] + "…"
    parsed = parse_suggestion(reply)
    footer = ""
    if parsed is not None:
        footer = "\n\n(YAML detectado — revise e faça commit em patterns/config se fizer sentido.)"
    return f"Revisão {item.job}/{item.id}:\n{reply}{footer}"
