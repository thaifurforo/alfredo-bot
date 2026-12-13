import httpx
import pytest
from thai_bot.ollama_client import check_ollama, generate


@pytest.mark.asyncio
async def test_check_ollama_ok():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/api/tags"
        return httpx.Response(200, json={"models": []})

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport, base_url="http://t") as client:
        assert await check_ollama("http://t", client=client) is True


@pytest.mark.asyncio
async def test_generate_returns_text():
    def handler(request: httpx.Request) -> httpx.Response:
        assert request.url.path == "/api/generate"
        return httpx.Response(200, json={"response": "olá"})

    transport = httpx.MockTransport(handler)
    async with httpx.AsyncClient(transport=transport, base_url="http://t") as client:
        text = await generate("http://t", "llama3.2", "diga oi", client=client)
        assert text == "olá"
