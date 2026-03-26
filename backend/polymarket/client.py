"""
Polymarket API client.
Gamma API  -> market metadata (questions, outcomes, volume)
CLOB API   -> live prices & orderbook
"""
import httpx
from typing import Optional
from config import settings


class PolymarketClient:
    def __init__(self):
        self.gamma = settings.gamma_api_url
        self.clob = settings.clob_api_url
        self._http = httpx.AsyncClient(timeout=15.0)

    async def close(self):
        await self._http.aclose()

    # ── Gamma API ──────────────────────────────────────────────────────────

    async def get_markets(
        self,
        limit: int = 50,
        offset: int = 0,
        active: bool = True,
        search: Optional[str] = None,
    ) -> list[dict]:
        params: dict = {
            "limit": limit,
            "offset": offset,
            "active": "true" if active else "false",
            "closed": "false",
            "order": "volume24hr",
            "ascending": "false",
        }
        if search:
            params["q"] = search
        resp = await self._http.get(f"{self.gamma}/markets", params=params)
        resp.raise_for_status()
        data = resp.json()
        # Gamma returns list or {"markets": [...]}
        return data if isinstance(data, list) else data.get("markets", [])

    async def get_market(self, market_id: str) -> dict:
        resp = await self._http.get(f"{self.gamma}/markets/{market_id}")
        resp.raise_for_status()
        return resp.json()

    async def get_events(self, limit: int = 20) -> list[dict]:
        params = {"limit": limit, "active": "true", "closed": "false",
                  "order": "volume", "ascending": "false"}
        resp = await self._http.get(f"{self.gamma}/events", params=params)
        resp.raise_for_status()
        data = resp.json()
        return data if isinstance(data, list) else data.get("events", [])

    # ── CLOB API ───────────────────────────────────────────────────────────

    async def get_price(self, token_id: str, side: str = "buy") -> Optional[float]:
        """Get best price for a token. side = 'buy' or 'sell'."""
        try:
            resp = await self._http.get(
                f"{self.clob}/price",
                params={"token_id": token_id, "side": side},
            )
            resp.raise_for_status()
            data = resp.json()
            price = float(data.get("price", 0))
            return price if price > 0 else None
        except Exception:
            return None

    async def get_prices_bulk(self, token_ids: list[str]) -> dict[str, float]:
        """Fetch prices for multiple tokens concurrently using the single-price endpoint."""
        if not token_ids:
            return {}
        import asyncio

        async def _one(tid: str):
            p = await self.get_price(tid, side="buy")
            return tid, p

        results = await asyncio.gather(*[_one(tid) for tid in token_ids])
        return {tid: p for tid, p in results if p is not None}

    async def get_orderbook(self, token_id: str) -> dict:
        try:
            resp = await self._http.get(f"{self.clob}/book", params={"token_id": token_id})
            resp.raise_for_status()
            return resp.json()
        except Exception:
            return {"bids": [], "asks": []}

    async def get_last_trade_price(self, token_id: str) -> Optional[float]:
        """Get last traded price for a token."""
        try:
            resp = await self._http.get(
                f"{self.clob}/last-trade-price",
                params={"token_id": token_id},
            )
            resp.raise_for_status()
            data = resp.json()
            price = float(data.get("price", 0))
            return price if price > 0 else None
        except Exception:
            return None


# Singleton
client = PolymarketClient()
