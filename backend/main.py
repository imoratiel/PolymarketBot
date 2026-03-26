"""
Polymarket Bot — FastAPI Backend
"""
import asyncio
import json
import logging
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from database import init_db
from api.routes import router
from bot.manager import bot_manager
from polymarket.client import client

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger(__name__)


# ── WebSocket connection manager ───────────────────────────────────────────

class ConnectionManager:
    def __init__(self):
        self.active: list[WebSocket] = []

    async def connect(self, ws: WebSocket):
        await ws.accept()
        self.active.append(ws)

    def disconnect(self, ws: WebSocket):
        self.active = [c for c in self.active if c is not ws]

    async def broadcast(self, data: Any):
        msg = json.dumps(data)
        dead = []
        for ws in self.active:
            try:
                await ws.send_text(msg)
            except Exception:
                dead.append(ws)
        for ws in dead:
            self.disconnect(ws)


ws_manager = ConnectionManager()


async def _broadcast(msg: dict):
    await ws_manager.broadcast(msg)


# ── Portfolio push task ────────────────────────────────────────────────────

async def _portfolio_push():
    """Push portfolio + market snapshot to all WS clients every 15s."""
    from paper_trading.engine import engine
    while True:
        try:
            if ws_manager.active:
                portfolio = await engine.get_portfolio_summary()
                await ws_manager.broadcast({"type": "portfolio", "data": portfolio})
        except Exception as e:
            logger.warning(f"Portfolio push error: {e}")
        await asyncio.sleep(15)


# ── Lifespan ───────────────────────────────────────────────────────────────

@asynccontextmanager
async def lifespan(app: FastAPI):
    await init_db()
    bot_manager.set_broadcaster(_broadcast)
    push_task = asyncio.create_task(_portfolio_push())
    cfg = await bot_manager.get_config()
    if cfg.get("enabled"):
        await bot_manager.start()
        logger.info("Bot auto-started (was running before shutdown)")
    logger.info("Polymarket bot backend started")
    yield
    push_task.cancel()
    await client.close()
    logger.info("Backend shutdown")


# ── App ────────────────────────────────────────────────────────────────────

app = FastAPI(title="Polymarket Bot", version="1.0.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router, prefix="/api")


@app.websocket("/ws")
async def websocket_endpoint(ws: WebSocket):
    await ws_manager.connect(ws)
    try:
        # Send initial state
        from paper_trading.engine import engine
        portfolio = await engine.get_portfolio_summary()
        positions = await engine.get_positions()
        cfg = await bot_manager.get_config()
        cfg["running"] = bot_manager.is_running
        await ws.send_text(json.dumps({"type": "init", "portfolio": portfolio, "positions": positions, "bot": cfg}))

        while True:
            data = await ws.receive_text()
            msg = json.loads(data)
            if msg.get("type") == "ping":
                await ws.send_text(json.dumps({"type": "pong"}))
    except WebSocketDisconnect:
        ws_manager.disconnect(ws)


@app.get("/health")
async def health():
    return {"status": "ok"}


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)
