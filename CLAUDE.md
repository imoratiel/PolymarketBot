# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Architecture

Two services orchestrated via `docker-compose.yml`:

- **backend/** — Python/FastAPI on port 8000. Fetches live market data from Polymarket, runs a paper trading engine, and exposes a REST + WebSocket API.
- **frontend/** — React/Vite/Tailwind SPA on port 3001 (nginx in Docker). Proxies `/api` and `/ws` to the backend via `nginx.conf`.

The frontend dev server (port 5173) proxies to the backend via `vite.config.ts` — use this for development instead of the Docker build.

### Backend key modules

- `main.py` — FastAPI app, WebSocket hub, lifespan (DB init, portfolio push task)
- `polymarket/client.py` — async httpx client for Gamma API (market metadata) and CLOB API (prices). `get_prices_bulk` uses concurrent single-price calls because the `/prices` bulk endpoint requires auth.
- `polymarket/enricher.py` — parses `clobTokenIds` (comes as a JSON-encoded string from Gamma), fetches prices, infers missing side as `1 - known_price`
- `paper_trading/engine.py` — buy/sell against live prices, SQLite persistence, portfolio summary
- `bot/manager.py` — async loop, runs strategy every `BOT_INTERVAL` seconds, logs to in-memory ring buffer, broadcasts via WebSocket
- `bot/strategies/` — `momentum.py`, `value.py`, `combined.py` (runs both with split budget). All implement `BaseStrategy.generate_signals(markets, positions) -> list[Signal]`
- `api/routes.py` — all REST endpoints under `/api`

### Data flow

Gamma API → `client.get_markets()` → `enrich_markets()` (adds yes/no prices from CLOB) → strategy `generate_signals()` → `engine.buy()/sell()` → SQLite → WebSocket broadcast to dashboard

### Database

SQLite at `polymarket.db` (Docker volume: `polymarket_polymarket_data`). Tables: `paper_balance`, `paper_positions`, `paper_trades`, `bot_config`. Initialized in `database.py:init_db()`.

## Commands

### Docker (production / autostart)

```bash
docker compose build && docker compose up -d   # full rebuild + start
docker compose build backend && docker compose up -d backend  # backend only
docker compose build frontend && docker compose up -d frontend  # frontend only
docker compose logs -f backend   # live logs
docker compose down              # stop (keeps volume/data)
docker compose down -v           # stop + DELETE database
```

**Frontend changes require `docker compose build frontend`** — nginx serves a static build, there is no hot reload in Docker.

> **Importante:** Después de editar código del backend o frontend, recuerda ejecutar el comando `docker compose build` correspondiente antes de que los cambios tomen efecto. No ejecutes este comando automáticamente — el usuario lo hace manualmente.

### Local development (hot reload)

```bash
# Backend
cd backend && .venv/Scripts/python main.py      # Windows
cd backend && .venv/bin/python main.py          # Linux/Mac

# Frontend (hot reload at http://localhost:5173)
cd frontend && npm run dev
```

### Setup from scratch

```bash
# Backend
cd backend && python -m venv .venv
.venv/Scripts/pip install -r requirements.txt   # Windows
# then run start_backend.bat or python main.py

# Frontend
cd frontend && npm install && npm run dev
```

## Configuration (env vars)

| Variable | Default | Description |
|----------|---------|-------------|
| `INITIAL_BALANCE` | `10000` | Starting paper balance in USD |
| `BOT_INTERVAL` | `60` | Seconds between bot ticks |
| `MAX_POSITIONS` | `5` | Max concurrent open positions |
| `MAX_POSITION_SIZE` | `200` | Max USD per position |
| `DB_PATH` | `polymarket.db` | SQLite path |

Bot parameters (`max_positions`, `max_position_size`, `min_probability`, `max_probability`, `min_volume`) are also configurable from the UI and persisted in `bot_config` table — these override env defaults at runtime.

## Strategies

| Strategy | Entry | Exit |
|----------|-------|------|
| **Momentum** | YES/NO price ≥ 0.70 | Stop-loss at −20% |
| **Value** | YES/NO price ≤ 0.05 | Take-profit at +30% |
| **Combined** | Runs both (60% momentum / 40% value budget) | Per-strategy rules |

## API endpoints

All under `/api`. Full interactive docs at `http://localhost:8000/docs`.

- `GET /api/markets` — list markets (`search`, `limit`, `offset` params)
- `GET /api/portfolio` — portfolio summary
- `GET /api/positions` — open positions with live P&L
- `GET /api/trades` — trade history
- `POST /api/trade/buy` / `POST /api/trade/sell` — manual orders
- `POST /api/paper/reset` — reset to initial balance
- `GET /api/bot/status`, `POST /api/bot/start`, `POST /api/bot/stop`, `PUT /api/bot/config`
- `WS /ws` — real-time portfolio and trade updates

## Important constraints

- The CLOB `/prices` bulk endpoint returns 400 — always use `get_prices_bulk()` which fires concurrent single `/price` calls.
- `clobTokenIds` from Gamma API is a JSON-encoded string, not a list — parsed in `enricher.py:parse_tokens()`.
- Token index 0 = YES, index 1 = NO (Polymarket convention).
- Bot strategies receive enriched market dicts — they must check `yes_price`/`no_price` for None before using them.
- Adding a new strategy: implement `BaseStrategy`, register it in `bot/manager.py:STRATEGIES`, add it to the `STRATEGIES` array in `frontend/src/components/BotControl.tsx`.
- Bot auto-resumes on backend restart if it was running — `enabled` flag is persisted in `bot_config` and checked in `main.py` lifespan.
