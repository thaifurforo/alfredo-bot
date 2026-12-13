import pytest

from thai_bot.exception_review import parse_suggestion, review_prompt, suggest_rule
from thai_bot.exceptions_queue import ExceptionItem


def test_review_prompt_includes_job_and_kind():
    item = ExceptionItem(
        id="exc-0001",
        job="financas",
        kind="pix_streaming_rateio",
        summary="Pix 12",
        payload={"amount": 12},
    )
    prompt = review_prompt(item)
    assert "financas" in prompt
    assert "pix_streaming_rateio" in prompt
    assert "yaml" in prompt.casefold()


def test_parse_suggestion_yaml_block():
    text = "diag\n```yaml\nsplit_patterns:\n  - novomerchant\n```\nnext"
    data = parse_suggestion(text)
    assert data == {"split_patterns": ["novomerchant"]}


@pytest.mark.asyncio
async def test_suggest_rule_uses_generate():
    item = ExceptionItem(
        id="exc-0002",
        job="email",
        kind="unmatched",
        summary="from weird",
        payload={},
    )

    async def fake_gen(prompt: str) -> str:
        assert "email" in prompt
        return "Diagnóstico.\n```yaml\nlabel: Outros\n```\nCommit se ok."

    reply = await suggest_rule(item, fake_gen)
    assert "Revisão email/exc-0002" in reply
    assert "YAML detectado" in reply
