@echo off
cd /d "%~dp0backend"

if not exist ".venv" (
    echo Creating Python virtualenv...
    python -m venv .venv
)

echo Installing dependencies...
.venv\Scripts\pip install -r requirements.txt

echo.
echo Starting backend on http://localhost:8000
.venv\Scripts\python main.py
pause
