#!/usr/bin/env bash
# Start backend + frontend in parallel

set -e
ROOT="$(cd "$(dirname "$0")" && pwd)"

echo "==> Starting Polymarket Bot"
echo ""

# Backend
cd "$ROOT/backend"
if [ ! -d ".venv" ]; then
  echo "==> Creating Python virtualenv..."
  python -m venv .venv
fi

echo "==> Installing backend dependencies..."
.venv/Scripts/pip install -r requirements.txt -q 2>/dev/null || \
  .venv/bin/pip install -r requirements.txt -q

echo "==> Starting backend on http://localhost:8000"
(.venv/Scripts/python main.py 2>&1 | sed 's/^/[backend] /' &) || \
  (.venv/bin/python main.py 2>&1 | sed 's/^/[backend] /' &)

# Frontend
cd "$ROOT/frontend"
if [ ! -d "node_modules" ]; then
  echo "==> Installing frontend dependencies..."
  npm install
fi

echo "==> Starting frontend on http://localhost:5173"
npm run dev
