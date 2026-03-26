"""Base strategy interface."""
from abc import ABC, abstractmethod
from typing import Optional


class Signal:
    """A trading signal emitted by a strategy."""
    def __init__(
        self,
        market_id: str,
        market_question: str,
        outcome: str,       # "YES" or "NO"
        token_id: str,
        action: str,        # "buy" or "sell"
        suggested_shares: float,
        confidence: float,  # 0-1
        reason: str,
        price: Optional[float] = None,
    ):
        self.market_id = market_id
        self.market_question = market_question
        self.outcome = outcome
        self.token_id = token_id
        self.action = action
        self.suggested_shares = suggested_shares
        self.confidence = confidence
        self.reason = reason
        self.price = price

    def to_dict(self) -> dict:
        return self.__dict__


class BaseStrategy(ABC):
    name: str = "base"

    @abstractmethod
    async def generate_signals(self, markets: list[dict], positions: list[dict]) -> list[Signal]:
        """Analyze markets and return buy/sell signals."""
        ...
