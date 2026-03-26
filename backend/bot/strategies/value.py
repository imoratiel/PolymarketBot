"""
Value Strategy
--------------
Buys outcomes that appear "cheap" based on volume/liquidity signals.
Logic:
  - If YES price < min_threshold (e.g. 0.10) and volume > min_volume → buy NO
  - If YES price > max_threshold (e.g. 0.90) and volume > min_volume → buy YES
  - Sell existing positions that have gained > take_profit_pct
"""
from bot.strategies.base import BaseStrategy, Signal


class ValueStrategy(BaseStrategy):
    name = "value"

    def __init__(
        self,
        min_probability: float = 0.05,
        max_probability: float = 0.95,
        min_volume: float = 5000.0,
        take_profit_pct: float = 0.3,
        position_size: float = 100.0,
    ):
        self.min_prob = min_probability
        self.max_prob = max_probability
        self.min_volume = min_volume
        self.take_profit_pct = take_profit_pct
        self.position_size = position_size

    async def generate_signals(self, markets: list[dict], positions: list[dict]) -> list[Signal]:
        signals: list[Signal] = []
        open_market_ids = {p["market_id"] for p in positions}

        # Take profit signals
        for pos in positions:
            curr = pos.get("current_price")
            avg = pos.get("avg_price", 0)
            if curr and avg and curr > avg * (1 + self.take_profit_pct):
                signals.append(Signal(
                    market_id=pos["market_id"],
                    market_question=pos["market_question"],
                    outcome=pos["outcome"],
                    token_id=pos["token_id"],
                    action="sell",
                    suggested_shares=pos["shares"],
                    confidence=0.9,
                    reason=f"Take profit: +{(curr/avg - 1)*100:.1f}%",
                    price=curr,
                ))

        # Buy signals from mispriced markets
        for market in markets:
            if market.get("id") in open_market_ids:
                continue

            volume = float(market.get("volume", 0) or market.get("volume24hr", 0) or 0)
            yes_price = market.get("yes_price")
            no_price = market.get("no_price")
            yes_token = market.get("yes_token_id")
            no_token = market.get("no_token_id")
            question = market.get("question", "")

            if volume < self.min_volume:
                continue

            # YES is very cheap → buy YES (underdog)
            if yes_price and yes_token and yes_price <= self.min_prob:
                shares = round(self.position_size / yes_price)
                signals.append(Signal(
                    market_id=market["id"],
                    market_question=question,
                    outcome="YES",
                    token_id=yes_token,
                    action="buy",
                    suggested_shares=shares,
                    confidence=0.6,
                    reason=f"YES underpriced at {yes_price:.3f}",
                    price=yes_price,
                ))

            # NO is very cheap → buy NO (consensus is too extreme)
            if no_price and no_token and no_price <= self.min_prob:
                shares = round(self.position_size / no_price)
                signals.append(Signal(
                    market_id=market["id"],
                    market_question=question,
                    outcome="NO",
                    token_id=no_token,
                    action="buy",
                    suggested_shares=shares,
                    confidence=0.6,
                    reason=f"NO underpriced at {no_price:.3f}",
                    price=no_price,
                ))

        return signals
