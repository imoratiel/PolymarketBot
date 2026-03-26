@echo off
cd /d "%~dp0frontend"

if not exist "node_modules" (
    echo Installing dependencies...
    npm install
)

echo.
echo Starting dashboard on http://localhost:5173
npm run dev
pause
