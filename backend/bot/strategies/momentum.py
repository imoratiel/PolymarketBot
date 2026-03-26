"""
Momentum Strategy
-----------------
Buys outcomes that are trending toward resolution (price > 0.7 and high volume)
and sells when price drops below stop-loss.
"""
from bot.strategies.base import BaseStrategy, Signal


class MomentumStrategy(BaseStrategy):
    name = "momentum"

    def __init__(
        self,
        entry_threshold: float = 0.70,
        stop_loss_pct: float = 0.20,
        min_volume: float = 10000.0,
        position_size: float = 150.0,
    ):
        self.entry_threshold = entry_threshold
        self.stop_loss = stop_loss_pct
        self.min_volume = min_volume
        self.position_size = position_size

    async def generate_signals(self, markets: list[dict], positions: list[dict]) -> list[Signal]:
        signals: list[Signal] = []
        open_market_ids = {p["market_id"] for p in positions}

        # Stop-loss exits
        for pos in positions:
            curr = pos.get("current_price")
            avg = pos.get("avg_price", 0)
            if curr and avg and curr < avg * (1 - self.stop_loss):
                signals.append(Signal(
                    market_id=pos["market_id"],
                    market_question=pos["market_question"],
                    outcome=pos["outcome"],
                    token_id=pos["token_id"],
                    action="sell",
                    suggested_shares=pos["shares"],
                    confidence=0.95,
                    reason=f"Stop-loss triggered: -{(1 - curr/avg)*100:.1f}%",
                    price=curr,
                ))

        # Momentum entries
        for market in markets:
            if market.get("id") in open_market_ids:
                continue

            volume = float(market.get("volume", 0) or market.get("volume24hr", 0) or 0)
            if volume < self.min_volume:
                continue

            yes_price = market.get("yes_price")
            no_price = market.get("no_price")
            question = market.get("question", "")

            # Strong YES momentum
            if yes_price and market.get("yes_token_id") and yes_price >= self.entry_threshold:
                cost = min(self.position_size, yes_price * 500)
                shares = round(cost / yes_price, 1)
                signals.append(Signal(
                    market_id=market["id"],
                    market_question=question,
                    outcome="YES",
                    token_id=market["yes_token_id"],
                    action="buy",
                    suggested_shares=shares,
                    confidence=min(yes_price, 0.98),
                    reason=f"Strong YES momentum at {yes_price:.2f}",
                    price=yes_price,
                ))

            # Strong NO momentum (YES is crashing)
            if no_price and market.get("no_token_id") and no_price >= self.entry_threshold:
                cost = min(self.position_size, no_price * 500)
                shares = round(cost / no_price, 1)
                signals.append(Signal(
                    market_id=market["id"],
                    market_question=question,
                    outcome="NO",
                    token_id=market["no_token_id"],
                    action="buy",
                    suggested_shares=shares,
                    confidence=min(no_price, 0.98),
                    reason=f"Strong NO momentum at {no_price:.2f}",
                    price=no_price,
                ))

        return signals
