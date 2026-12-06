@echo off
REM Start the RemasLand chatbot with Docker (Windows). Double-click this file.
cd /d "%~dp0"

docker info >nul 2>&1
if errorlevel 1 (
  echo Docker is not running. Start Docker Desktop first, then run this file again.
  pause
  exit /b 1
)

if not exist .env (
  echo The .env file is missing. Copy .env.example to .env and fill in the keys.
  pause
  exit /b 1
)

if not exist menu mkdir menu
if not exist menu\menu.xlsx copy chatbot\data\menu.xlsx menu\menu.xlsx

docker compose up -d --build
if errorlevel 1 (
  echo Something went wrong. Send the error above to the developer.
  pause
  exit /b 1
)

echo.
echo Chatbot is running. Check: http://localhost:5001/health
echo To stop it:  docker compose down
pause
