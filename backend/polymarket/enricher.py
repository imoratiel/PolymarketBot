"""
Enriches raw Gamma market dicts with live CLOB prices.
"""
from polymarket.client import client


def parse_tokens(market: dict) -> list[dict]:
    """Extract YES/NO token info from a market dict."""
    import json as _json

    raw = market.get("tokens") or market.get("clobTokenIds")
    if not raw:
        return []

    # Gamma returns clobTokenIds as a JSON-encoded string
    if isinstance(raw, str):
        try:
            raw = _json.loads(raw)
        except Exception:
            return []

    # Now raw is a list — items can be dicts or plain token-id strings
    # Polymarket convention: index 0 = YES, index 1 = NO
    outcomes = ["YES", "NO"]
    result = []
    for i, t in enumerate(raw):
        outcome = outcomes[i] if i < len(outcomes) else str(i)
        if isinstance(t, dict):
            if "outcome" not in t:
                t = dict(t, outcome=outcome)
            result.append(t)
        else:
            result.append({"token_id": str(t), "outcome": outcome})
    return result


async def enrich_market(market: dict) -> dict:
    """Add live price fields to a market dict."""
    tokens = parse_tokens(market)
    enriched = dict(market)
    enriched["yes_token_id"] = None
    enriched["no_token_id"] = None
    enriched["yes_price"] = None
    enriched["no_price"] = None

    for t in tokens:
        outcome = (t.get("outcome") or "").upper()
        tid = t.get("token_id") or t.get("tokenId")
        if not tid:
            continue
        if outcome == "YES":
            enriched["yes_token_id"] = tid
        elif outcome == "NO":
            enriched["no_token_id"] = tid

    # Fetch prices
    ids = [t for t in [enriched["yes_token_id"], enriched["no_token_id"]] if t]
    if ids:
        prices = await client.get_prices_bulk(ids)
        if enriched["yes_token_id"]:
            enriched["yes_price"] = prices.get(enriched["yes_token_id"])
        if enriched["no_token_id"]:
            enriched["no_price"] = prices.get(enriched["no_token_id"])

    # Fallback: if one side is missing, infer from the other (YES + NO ≈ 1)
    if enriched["yes_price"] is not None and enriched["no_price"] is None:
        enriched["no_price"] = round(1 - enriched["yes_price"], 4)
    elif enriched["no_price"] is not None and enriched["yes_price"] is None:
        enriched["yes_price"] = round(1 - enriched["no_price"], 4)

    return enriched


async def enrich_markets(markets: list[dict]) -> list[dict]:
    import asyncio
    return await asyncio.gather(*[enrich_market(m) for m in markets])
