from unittest.mock import AsyncMock

import pytest

from core.ai_parser import AutonomousAgentCore


@pytest.mark.asyncio
async def test_parser_never_invents_default_price(monkeypatch: pytest.MonkeyPatch) -> None:
    agent = AutonomousAgentCore()
    monkeypatch.setattr(agent.toolkit, "tool_fetch_url", AsyncMock(return_value=""))
    monkeypatch.setattr(agent.toolkit, "tool_search_live_fallback", AsyncMock(return_value=None))
    monkeypatch.setattr(agent, "_reason_with_llm", AsyncMock(return_value=None))

    result = await agent.run("https://example.com/product/example-item")

    assert result["price"] == 0
