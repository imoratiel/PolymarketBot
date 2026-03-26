# Polymarket Bot

A paper trading simulator for [Polymarket](https://polymarket.com) prediction markets. Fetches live market data, runs automated strategies, and provides a real-time dashboard — without risking real money.

![Dashboard](https://img.shields.io/badge/stack-FastAPI%20%2B%20React-blueviolet)
![License](https://img.shields.io/badge/license-MIT-green)

---

## Features

- **Live market data** — pulls markets and prices from Polymarket's Gamma and CLOB APIs
- **Automated trading bot** — 3 built-in strategies (Momentum, Value, Combined)
- **Paper trading engine** — simulates buys/sells against real prices, tracks P&L
- **Real-time dashboard** — WebSocket-powered React UI with portfolio, positions, and trade history
- **Persistent state** — SQLite database survives restarts; bot auto-resumes if it was running

---

## Architecture

```
┌─────────────────────────────────────────────────┐
│                  Docker Compose                  │
│                                                  │
│  ┌──────────────────┐   ┌──────────────────────┐ │
│  │   Backend :8000  │   │   Frontend :3001     │ │
│  │  FastAPI + SQLite│◄──│   React + Nginx      │ │
│  │                  │   │                      │ │
│  │  Gamma API  ─────┤   │  /api  → backend     │ │
│  │  CLOB API   ─────┤   │  /ws   → backend     │ │
│  └──────────────────┘   └──────────────────────┘ │
└─────────────────────────────────────────────────┘
```

- **Backend** (`/backend`) — Python/FastAPI on port 8000. Fetches market data, runs the paper trading engine, and serves a REST + WebSocket API.
- **Frontend** (`/frontend`) — React/Vite/Tailwind SPA on port 3001 (nginx in Docker) or 5173 in dev mode.

---

## Strategies

| Strategy | Logic | Entry | Exit |
|----------|-------|-------|------|
| **Momentum** | Follows high-confidence markets | YES/NO price ≥ 0.70 | Stop-loss at −20% |
| **Value** | Contrarian bets on underpriced outcomes | YES/NO price ≤ 0.05 | Take-profit at +30% |
| **Combined** | Runs both simultaneously | 60% momentum / 40% value budget split | Per-strategy rules |

---

## Quick Start

### Prerequisites

- [Docker](https://docs.docker.com/get-docker/) and Docker Compose
- Or: Python 3.12+ and Node.js 20+ for local development

### Docker (recommended)

```bash
git clone https://github.com/your-username/polymarket-bot.git
cd polymarket-bot

docker compose build
docker compose up -d

# View logs
docker compose logs -f backend
```

- Dashboard: http://localhost:3001
- API: http://localhost:8000
- API docs: http://localhost:8000/docs

### Local development (hot reload)

```bash
# Backend
cd backend
python -m venv .venv
.venv/Scripts/pip install -r requirements.txt   # Windows
# .venv/bin/pip install -r requirements.txt     # Linux/Mac
python main.py

# Frontend (separate terminal)
cd frontend
npm install
npm run dev
```

Frontend dev server: http://localhost:5173

---

## Configuration

Environment variables for the backend (set in `docker-compose.yml` or your shell):

| Variable | Default | Description |
|----------|---------|-------------|
| `INITIAL_BALANCE` | `10000` | Starting paper balance in USD |
| `BOT_INTERVAL` | `60` | Seconds between bot ticks |
| `DB_PATH` | `polymarket.db` | SQLite database path |

Bot parameters are configurable from the UI and persisted in the database.

---

## API Reference

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/markets` | List markets (supports `search`, `limit`, `offset`) |
| `GET` | `/api/portfolio` | Current portfolio summary |
| `GET` | `/api/positions` | Open positions with live P&L |
| `GET` | `/api/trades` | Trade history |
| `POST` | `/api/trade/buy` | Manual buy order |
| `POST` | `/api/trade/sell` | Manual sell order |
| `POST` | `/api/paper/reset` | Reset portfolio to initial state |
| `GET` | `/api/bot/status` | Bot status + recent log |
| `POST` | `/api/bot/start` | Start the bot |
| `POST` | `/api/bot/stop` | Stop the bot |
| `PUT` | `/api/bot/config` | Update bot parameters |
| `WS` | `/ws` | Real-time portfolio and trade updates |

Full interactive docs at `/docs` (Swagger UI).

---

## Project Structure

```
polymarket-bot/
├── backend/
│   ├── main.py                 # FastAPI app + WebSocket hub
│   ├── database.py             # SQLite schema & init
│   ├── config.py               # Settings from env vars
│   ├── api/routes.py           # REST endpoints
│   ├── bot/
│   │   ├── manager.py          # Bot loop & orchestration
│   │   └── strategies/
│   │       ├── base.py         # BaseStrategy + Signal model
│   │       ├── momentum.py
│   │       ├── value.py
│   │       └── combined.py
│   ├── paper_trading/engine.py # Buy/sell simulation + P&L
│   └── polymarket/
│       ├── client.py           # Gamma & CLOB API client
│       └── enricher.py         # Price enrichment
├── frontend/
│   └── src/
│       ├── App.tsx             # Shell + tab navigation
│       └── components/
│           ├── Dashboard.tsx   # Portfolio overview + P&L chart
│           ├── Markets.tsx     # Market browser + trade modal
│           ├── BotControl.tsx  # Bot config + live log
│           └── TradeHistory.tsx
├── docker-compose.yml
└── CLAUDE.md
```

---

## Adding a Custom Strategy

1. Create `backend/bot/strategies/my_strategy.py` extending `BaseStrategy`:

```python
from bot.strategies.base import BaseStrategy, Signal

class MyStrategy(BaseStrategy):
    name = "my_strategy"

    async def generate_signals(self, markets, positions) -> list[Signal]:
        signals = []
        for market in markets:
            yes_price = market.get("yes_price")
            if yes_price is None:
                continue
            # your logic here
            signals.append(Signal(
                market_id=market["id"],
                market_question=market["question"],
                outcome="YES",
                action="buy",
                price=yes_price,
                suggested_shares=self.position_size / yes_price,
                confidence=0.8,
                reason="custom reason",
            ))
        return signals
```

2. Register it in `backend/bot/manager.py`:

```python
from bot.strategies.my_strategy import MyStrategy

STRATEGIES = {
    "momentum": MomentumStrategy,
    "value": ValueStrategy,
    "combined": CombinedStrategy,
    "my_strategy": MyStrategy,   # add here
}
```

3. Add it to the UI selector in `frontend/src/components/BotControl.tsx`:

```tsx
const STRATEGIES = ["momentum", "value", "combined", "my_strategy"];
```

---

## Notes

- This is a **paper trading** simulator — no real funds are used or required.
- The CLOB `/prices` bulk endpoint is broken (returns 400); prices are fetched via concurrent individual calls.
- `clobTokenIds` from the Gamma API is a JSON-encoded string, not a list — handled in `enricher.py`.
- Token index 0 = YES, index 1 = NO (Polymarket convention).

---

## License

MIT
