"""
Paper Trading Engine
--------------------
Simulates buy/sell orders against live Polymarket prices.
All state lives in SQLite (no real money ever touched).
"""
from __future__ import annotations
import json
from datetime import datetime
from typing import Optional

import aiosqlite

from config import settings
from polymarket.client import client


class PaperTradingError(Exception):
    pass


class PaperTradingEngine:

    def __init__(self, db_path: str = settings.db_path):
        self.db_path = db_path

    # ── Balance ────────────────────────────────────────────────────────────

    async def get_balance(self) -> float:
        async with aiosqlite.connect(self.db_path) as db:
            row = await (await db.execute("SELECT balance FROM paper_balance WHERE id=1")).fetchone()
            return row[0] if row else settings.initial_balance

    async def _set_balance(self, db: aiosqlite.Connection, amount: float):
        await db.execute(
            "UPDATE paper_balance SET balance=?, updated_at=CURRENT_TIMESTAMP WHERE id=1",
            (round(amount, 6),),
        )

    # ── Buy ────────────────────────────────────────────────────────────────

    async def buy(
        self,
        market_id: str,
        market_question: str,
        outcome: str,          # "YES" or "NO"
        token_id: str,
        shares: float,
        price: Optional[float] = None,  # if None, fetches live price
        trade_type: str = "manual",
        strategy: Optional[str] = None,
    ) -> dict:
        if shares <= 0:
            raise PaperTradingError("shares must be positive")

        # Get live price if not supplied
        if price is None:
            price = await client.get_price(token_id, side="buy")
            if price is None:
                raise PaperTradingError(f"Could not fetch price for token {token_id}")

        if not (0 < price <= 1):
            raise PaperTradingError(f"Invalid price {price}")

        total_cost = round(shares * price, 6)

        async with aiosqlite.connect(self.db_path) as db:
            balance = (await (await db.execute("SELECT balance FROM paper_balance WHERE id=1")).fetchone())[0]

            if total_cost > balance:
                raise PaperTradingError(
                    f"Insufficient balance: need ${total_cost:.2f}, have ${balance:.2f}"
                )

            new_balance = balance - total_cost
            await self._set_balance(db, new_balance)

            # Upsert position (average in if already open)
            existing = await (await db.execute(
                "SELECT id, shares, avg_price FROM paper_positions "
                "WHERE market_id=? AND outcome=? AND status='open'",
                (market_id, outcome),
            )).fetchone()

            if existing:
                pos_id, old_shares, old_avg = existing
                new_shares = old_shares + shares
                new_avg = (old_shares * old_avg + shares * price) / new_shares
                await db.execute(
                    "UPDATE paper_positions SET shares=?, avg_price=? WHERE id=?",
                    (round(new_shares, 6), round(new_avg, 6), pos_id),
                )
            else:
                await db.execute(
                    "INSERT INTO paper_positions "
                    "(market_id, market_question, outcome, token_id, shares, avg_price) "
                    "VALUES (?,?,?,?,?,?)",
                    (market_id, market_question, outcome, token_id,
                     round(shares, 6), round(price, 6)),
                )

            # Log trade
            await db.execute(
                "INSERT INTO paper_trades "
                "(market_id, market_question, outcome, token_id, side, shares, price, "
                "total_cost, trade_type, strategy) VALUES (?,?,?,?,?,?,?,?,?,?)",
                (market_id, market_question, outcome, token_id, "buy",
                 round(shares, 6), round(price, 6), round(total_cost, 6),
                 trade_type, strategy),
            )
            await db.commit()

        return {
            "action": "buy",
            "market_id": market_id,
            "outcome": outcome,
            "shares": shares,
            "price": price,
            "total_cost": total_cost,
            "balance_after": round(new_balance, 2),
        }

    # ── Sell ───────────────────────────────────────────────────────────────

    async def sell(
        self,
        position_id: int,
        shares: Optional[float] = None,   # None = sell all
        price: Optional[float] = None,
        trade_type: str = "manual",
        strategy: Optional[str] = None,
    ) -> dict:
        async with aiosqlite.connect(self.db_path) as db:
            pos = await (await db.execute(
                "SELECT id, market_id, market_question, outcome, token_id, shares, avg_price "
                "FROM paper_positions WHERE id=? AND status='open'",
                (position_id,),
            )).fetchone()

            if not pos:
                raise PaperTradingError(f"No open position with id {position_id}")

            pos_id, market_id, market_question, outcome, token_id, pos_shares, avg_price = pos
            sell_shares = shares if shares and shares < pos_shares else pos_shares

            if price is None:
                price = await client.get_price(token_id, side="sell")
                if price is None:
                    raise PaperTradingError(f"Could not fetch price for token {token_id}")

            proceeds = round(sell_shares * price, 6)
            pnl = round(sell_shares * (price - avg_price), 6)

            balance = (await (await db.execute(
                "SELECT balance FROM paper_balance WHERE id=1"
            )).fetchone())[0]
            new_balance = balance + proceeds
            await self._set_balance(db, new_balance)

            remaining = round(pos_shares - sell_shares, 6)
            if remaining <= 0.0001:
                await db.execute(
                    "UPDATE paper_positions SET status='closed' WHERE id=?", (pos_id,)
                )
            else:
                await db.execute(
                    "UPDATE paper_positions SET shares=? WHERE id=?", (remaining, pos_id)
                )

            await db.execute(
                "INSERT INTO paper_trades "
                "(market_id, market_question, outcome, token_id, side, shares, price, "
                "total_cost, pnl, trade_type, strategy) VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (market_id, market_question, outcome, token_id, "sell",
                 round(sell_shares, 6), round(price, 6), round(proceeds, 6),
                 round(pnl, 6), trade_type, strategy),
            )
            await db.commit()

        return {
            "action": "sell",
            "market_id": market_id,
            "outcome": outcome,
            "shares": sell_shares,
            "price": price,
            "proceeds": proceeds,
            "pnl": pnl,
            "balance_after": round(new_balance, 2),
        }

    # ── Positions ──────────────────────────────────────────────────────────

    async def get_positions(self) -> list[dict]:
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            rows = await (await db.execute(
                "SELECT * FROM paper_positions WHERE status='open' ORDER BY opened_at DESC"
            )).fetchall()
            positions = [dict(r) for r in rows]

        # Enrich with current prices
        token_ids = [p["token_id"] for p in positions if p.get("token_id")]
        if token_ids:
            prices = await client.get_prices_bulk(token_ids)
            for p in positions:
                curr = prices.get(p["token_id"])
                p["current_price"] = curr
                if curr:
                    p["unrealized_pnl"] = round(p["shares"] * (curr - p["avg_price"]), 4)
                    p["current_value"] = round(p["shares"] * curr, 4)
                else:
                    p["unrealized_pnl"] = 0.0
                    p["current_value"] = round(p["shares"] * p["avg_price"], 4)
        return positions

    # ── Trade history ──────────────────────────────────────────────────────

    async def get_trades(self, limit: int = 100) -> list[dict]:
        async with aiosqlite.connect(self.db_path) as db:
            db.row_factory = aiosqlite.Row
            rows = await (await db.execute(
                "SELECT * FROM paper_trades ORDER BY timestamp DESC LIMIT ?", (limit,)
            )).fetchall()
            return [dict(r) for r in rows]

    # ── Portfolio summary ──────────────────────────────────────────────────

    async def get_portfolio_summary(self) -> dict:
        balance = await self.get_balance()
        positions = await self.get_positions()

        invested = sum(p["shares"] * p["avg_price"] for p in positions)
        current_value = sum(p.get("current_value", p["shares"] * p["avg_price"]) for p in positions)
        unrealized_pnl = sum(p.get("unrealized_pnl", 0) for p in positions)

        # Realized PnL from closed trades
        async with aiosqlite.connect(self.db_path) as db:
            row = await (await db.execute(
                "SELECT COALESCE(SUM(pnl),0) FROM paper_trades WHERE side='sell'"
            )).fetchone()
            realized_pnl = row[0] if row else 0.0

        total_equity = balance + current_value
        initial = settings.initial_balance

        return {
            "balance": round(balance, 2),
            "invested": round(invested, 2),
            "current_value": round(current_value, 2),
            "total_equity": round(total_equity, 2),
            "unrealized_pnl": round(unrealized_pnl, 2),
            "realized_pnl": round(realized_pnl, 2),
            "total_pnl": round(unrealized_pnl + realized_pnl, 2),
            "total_return_pct": round((total_equity - initial) / initial * 100, 2),
            "open_positions": len(positions),
        }

    async def reset(self):
        """Reset paper trading to initial state."""
        async with aiosqlite.connect(self.db_path) as db:
            await db.execute("UPDATE paper_balance SET balance=? WHERE id=1", (settings.initial_balance,))
            await db.execute("UPDATE paper_positions SET status='closed'")
            await db.commit()


engine = PaperTradingEngine()
