"""
Bot Manager
-----------
Runs strategies on a schedule, executes signals via the paper trading engine,
and broadcasts status updates over WebSocket.
"""
import asyncio
import json
import logging
from datetime import datetime
from typing import Optional

import aiosqlite

from config import settings
from paper_trading.engine import engine
from polymarket.client import client
from polymarket.enricher import enrich_markets
from bot.strategies.momentum import MomentumStrategy
from bot.strategies.value import ValueStrategy
from bot.strategies.combined import CombinedStrategy
from bot.strategies.base import Signal

logger = logging.getLogger(__name__)

STRATEGIES = {
    "momentum": MomentumStrategy,
    "value": ValueStrategy,
    "combined": CombinedStrategy,
}


class BotManager:
    def __init__(self):
        self._task: Optional[asyncio.Task] = None
        self._log: list[dict] = []   # in-memory last-N log entries
        self._ws_broadcast = None    # injected by main.py

    def set_broadcaster(self, fn):
        self._ws_broadcast = fn

    async def _broadcast(self, msg: dict):
        if self._ws_broadcast:
            await self._ws_broadcast(msg)

    # ── Config ─────────────────────────────────────────────────────────────

    async def get_config(self) -> dict:
        async with aiosqlite.connect(settings.db_path) as db:
            db.row_factory = aiosqlite.Row
            row = await (await db.execute("SELECT * FROM bot_config WHERE id=1")).fetchone()
            if not row:
                return {}
            d = dict(row)
            try:
                d["settings"] = json.loads(d.get("settings") or "{}")
            except Exception:
                d["settings"] = {}
            d["running"] = self._task is not None and not self._task.done()
            return d

    async def update_config(self, **kwargs) -> dict:
        allowed = {"strategy", "max_position_size", "max_positions",
                   "min_probability", "max_probability", "min_volume"}
        fields = {k: v for k, v in kwargs.items() if k in allowed}
        if not fields:
            return await self.get_config()
        sets = ", ".join(f"{k}=?" for k in fields)
        async with aiosqlite.connect(settings.db_path) as db:
            await db.execute(f"UPDATE bot_config SET {sets} WHERE id=1", list(fields.values()))
            await db.commit()
        return await self.get_config()

    # ── Start / Stop ───────────────────────────────────────────────────────

    async def start(self):
        if self._task and not self._task.done():
            return
        async with aiosqlite.connect(settings.db_path) as db:
            await db.execute("UPDATE bot_config SET enabled=1 WHERE id=1")
            await db.commit()
        self._task = asyncio.create_task(self._loop())
        self._append_log("Bot started")
        await self._broadcast({"type": "bot_status", "running": True})
        logger.info("Bot started")

    async def stop(self):
        async with aiosqlite.connect(settings.db_path) as db:
            await db.execute("UPDATE bot_config SET enabled=0 WHERE id=1")
            await db.commit()
        if self._task:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None
        self._append_log("Bot stopped")
        await self._broadcast({"type": "bot_status", "running": False})
        logger.info("Bot stopped")

    @property
    def is_running(self) -> bool:
        return self._task is not None and not self._task.done()

    # ── Main loop ──────────────────────────────────────────────────────────

    async def _loop(self):
        while True:
            try:
                await self._tick()
            except asyncio.CancelledError:
                raise
            except Exception as e:
                logger.exception("Bot tick error")
                self._append_log(f"Error: {e}")
            await asyncio.sleep(settings.bot_interval_seconds)

    async def _tick(self):
        cfg = await self.get_config()
        strategy_name = cfg.get("strategy", "momentum")
        strategy_cls = STRATEGIES.get(strategy_name, MomentumStrategy)
        strategy = strategy_cls(
            min_volume=cfg.get("min_volume", 1000.0),
            position_size=cfg.get("max_position_size", 200.0),
        )

        # Fetch & enrich markets
        raw_markets = await client.get_markets(limit=100)
        markets = await enrich_markets(raw_markets[:30])  # limit to 30 to avoid rate limits

        priced = sum(1 for m in markets if m.get("yes_price") is not None)
        self._append_log(
            f"Tick [{strategy_name}] — {len(markets)} mercados, {priced} con precio"
        )

        # Get current positions
        positions = await engine.get_positions()
        portfolio = await engine.get_portfolio_summary()

        max_pos = int(cfg.get("max_positions", 5))
        open_count = len(positions)

        # Generate signals
        signals: list[Signal] = await strategy.generate_signals(markets, positions)
        buy_signals = [s for s in signals if s.action == "buy"]
        sell_signals = [s for s in signals if s.action == "sell"]
        self._append_log(
            f"Señales: {len(buy_signals)} compra, {len(sell_signals)} venta "
            f"| Posiciones: {open_count}/{max_pos} | Balance: ${portfolio['balance']:.2f}"
        )

        executed = []
        for sig in signals:
            try:
                if sig.action == "buy" and open_count >= max_pos:
                    continue

                if sig.action == "buy":
                    balance = portfolio["balance"]
                    cost = sig.suggested_shares * (sig.price or 0.5)
                    if cost > balance:
                        continue
                    result = await engine.buy(
                        market_id=sig.market_id,
                        market_question=sig.market_question,
                        outcome=sig.outcome,
                        token_id=sig.token_id,
                        shares=sig.suggested_shares,
                        price=sig.price,
                        trade_type="bot",
                        strategy=strategy.name,
                    )
                    open_count += 1
                    executed.append({"signal": sig.to_dict(), "result": result})
                    self._append_log(
                        f"BUY {sig.outcome} on '{sig.market_question[:40]}' "
                        f"@ {sig.price:.3f} × {sig.suggested_shares} — {sig.reason}"
                    )

                elif sig.action == "sell":
                    # Find matching open position id
                    pos = next(
                        (p for p in positions
                         if p["market_id"] == sig.market_id and p["outcome"] == sig.outcome),
                        None,
                    )
                    if pos:
                        result = await engine.sell(
                            position_id=pos["id"],
                            trade_type="bot",
                            strategy=strategy.name,
                        )
                        open_count -= 1
                        executed.append({"signal": sig.to_dict(), "result": result})
                        self._append_log(
                            f"SELL {sig.outcome} on '{sig.market_question[:40]}' "
                            f"@ {sig.price:.3f} — {sig.reason}"
                        )

            except Exception as e:
                self._append_log(f"Signal error: {e}")

        if executed:
            await self._broadcast({"type": "trades", "trades": executed})

        summary = await engine.get_portfolio_summary()
        await self._broadcast({"type": "portfolio", "data": summary})

    # ── Log ────────────────────────────────────────────────────────────────

    def _append_log(self, msg: str):
        entry = {"ts": datetime.utcnow().isoformat(), "msg": msg}
        self._log.append(entry)
        self._log = self._log[-200:]  # keep last 200

    def get_log(self, limit: int = 50) -> list[dict]:
        return list(reversed(self._log[-limit:]))


bot_manager = BotManager()
