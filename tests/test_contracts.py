import pytest
from pydantic import ValidationError

import main
from main import (
    CompareRequest,
    TrackRequest,
    build_universal_arbitrage_matrix,
    compute_ai_price_predictions,
    health_check,
)


def test_compare_request_normalizes_url() -> None:
    request = CompareRequest(url="example.com/product")
    assert request.url == "https://example.com/product"


def test_track_request_rejects_non_positive_price() -> None:
    with pytest.raises(ValidationError):
        TrackRequest(
            title="Example",
            query_used="Example",
            target_price=0,
            phone_number="9876543210",
            source_url="https://example.com/product",
        )


@pytest.mark.asyncio
async def test_forecast_contract_does_not_fabricate_predictions() -> None:
    result = await compute_ai_price_predictions("Example product", 1000, "Example")

    assert result["status"] == "insufficient_history"
    assert result["upcoming_days_forecast"] == []
    assert result["major_sales_radar"] == []
    assert result["lowest_ever"] == 1000


@pytest.mark.asyncio
async def test_health_contract() -> None:
    assert await health_check() == {"status": "ok", "service": "omni-chain"}


@pytest.mark.asyncio
async def test_unverified_search_snippet_cannot_become_cheapest(monkeypatch: pytest.MonkeyPatch) -> None:
    async def fake_discovery(_query: str, _title: str):
        return {
            "Amazon India": {
                "platform": "Amazon India",
                "host": "amazon.in",
                "price": 500,
                "url": "https://amazon.in/s?k=example",
                "verified": False,
                "evidence": "search_snippet",
            }
        }

    monkeypatch.setattr(main, "discover_market_prices", fake_discovery)
    matrix = await build_universal_arbitrage_matrix(
        anchor_price=1000,
        anchor_url="https://example.com/product",
        anchor_title="Example",
        query="Example",
    )

    anchor = matrix[0]
    snippet = next(store for store in matrix if store["platform"] == "Amazon India")
    assert anchor["is_cheapest"] is True
    assert snippet["verified"] is False
    assert snippet["is_cheapest"] is False
