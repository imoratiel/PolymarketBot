"""
Combined Strategy
-----------------
Runs Momentum and Value simultaneously with separate budgets.
momentum_pct: fraction of max_position_size allocated to momentum signals
value_pct:    fraction allocated to value signals
"""
from bot.strategies.base import BaseStrategy, Signal
from bot.strategies.momentum import MomentumStrategy
from bot.strategies.value import ValueStrategy


class CombinedStrategy(BaseStrategy):
    name = "combined"

    def __init__(
        self,
        momentum_pct: float = 0.6,
        value_pct: float = 0.4,
        min_volume: float = 5000.0,
        position_size: float = 200.0,
    ):
        self.momentum = MomentumStrategy(
            min_volume=min_volume,
            position_size=round(position_size * momentum_pct, 2),
        )
        self.value = ValueStrategy(
            min_volume=min_volume,
            position_size=round(position_size * value_pct, 2),
        )

    async def generate_signals(self, markets: list[dict], positions: list[dict]) -> list[Signal]:
        m_signals = await self.momentum.generate_signals(markets, positions)
        v_signals = await self.value.generate_signals(markets, positions)

        # Tag signals with source so the log shows which sub-strategy fired
        for s in m_signals:
            s.reason = f"[momentum] {s.reason}"
        for s in v_signals:
            s.reason = f"[value] {s.reason}"

        return m_signals + v_signals
