from __future__ import annotations

import httpx


async def check_ollama(
    base_url: str, client: httpx.AsyncClient | None = None
) -> bool:
    owns = client is None
    client = client or httpx.AsyncClient(
        base_url=base_url, timeout=30.0, trust_env=False
    )
    try:
        r = await client.get("/api/tags")
        return r.status_code == 200
    except httpx.HTTPError:
        return False
    finally:
        if owns:
            await client.aclose()


async def generate(
    base_url: str,
    model: str,
    prompt: str,
    client: httpx.AsyncClient | None = None,
) -> str:
    owns = client is None
    client = client or httpx.AsyncClient(
        base_url=base_url, timeout=120.0, trust_env=False
    )
    try:
        r = await client.post(
            "/api/generate",
            json={"model": model, "prompt": prompt, "stream": False},
        )
        r.raise_for_status()
        return str(r.json().get("response", "")).strip()
    finally:
        if owns:
            await client.aclose()
