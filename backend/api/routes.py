from __future__ import annotations
from typing import Optional
from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel

from polymarket.client import client
from polymarket.enricher import enrich_markets, enrich_market
from paper_trading.engine import engine
from bot.manager import bot_manager

router = APIRouter()


# ── Markets ────────────────────────────────────────────────────────────────

@router.get("/markets")
async def list_markets(
    limit: int = Query(default=30, le=100),
    offset: int = 0,
    search: Optional[str] = None,
    enrich: bool = True,
):
    markets = await client.get_markets(limit=limit, offset=offset, search=search)
    if enrich:
        markets = await enrich_markets(markets)
    return {"markets": markets, "total": len(markets)}


@router.get("/markets/{market_id}")
async def get_market(market_id: str):
    try:
        market = await client.get_market(market_id)
    except Exception:
        raise HTTPException(status_code=404, detail="Market not found")
    return await enrich_market(market)


@router.get("/markets/{market_id}/orderbook")
async def get_orderbook(market_id: str, token_id: str = Query(...)):
    return await client.get_orderbook(token_id)


# ── Portfolio ──────────────────────────────────────────────────────────────

@router.get("/portfolio")
async def get_portfolio():
    return await engine.get_portfolio_summary()


# ── Positions ──────────────────────────────────────────────────────────────

@router.get("/positions")
async def get_positions():
    return await engine.get_positions()


# ── Trades ─────────────────────────────────────────────────────────────────

@router.get("/trades")
async def get_trades(limit: int = Query(default=100, le=500)):
    return await engine.get_trades(limit=limit)


class BuyRequest(BaseModel):
    market_id: str
    market_question: str
    outcome: str          # YES or NO
    token_id: str
    shares: float
    price: Optional[float] = None


class SellRequest(BaseModel):
    position_id: int
    shares: Optional[float] = None
    price: Optional[float] = None


@router.post("/trade/buy")
async def buy(req: BuyRequest):
    try:
        result = await engine.buy(
            market_id=req.market_id,
            market_question=req.market_question,
            outcome=req.outcome.upper(),
            token_id=req.token_id,
            shares=req.shares,
            price=req.price,
        )
        return result
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/trade/sell")
async def sell(req: SellRequest):
    try:
        result = await engine.sell(
            position_id=req.position_id,
            shares=req.shares,
            price=req.price,
        )
        return result
    except Exception as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/paper/reset")
async def reset_paper():
    await engine.reset()
    return {"ok": True, "message": "Paper trading reset"}


# ── Bot ────────────────────────────────────────────────────────────────────

@router.get("/bot/status")
async def bot_status():
    cfg = await bot_manager.get_config()
    cfg["running"] = bot_manager.is_running
    cfg["log"] = bot_manager.get_log(20)
    return cfg


@router.post("/bot/start")
async def bot_start():
    await bot_manager.start()
    return {"running": True}


@router.post("/bot/stop")
async def bot_stop():
    await bot_manager.stop()
    return {"running": False}


class BotConfigUpdate(BaseModel):
    strategy: Optional[str] = None
    max_position_size: Optional[float] = None
    max_positions: Optional[int] = None
    min_probability: Optional[float] = None
    max_probability: Optional[float] = None
    min_volume: Optional[float] = None


@router.put("/bot/config")
async def update_bot_config(req: BotConfigUpdate):
    updates = req.model_dump(exclude_none=True)
    return await bot_manager.update_config(**updates)


@router.get("/bot/log")
async def bot_log(limit: int = 50):
    return bot_manager.get_log(limit)
