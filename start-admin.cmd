@echo off
setlocal
cd /d "%~dp0"
docker info >nul 2>&1
if errorlevel 1 (
  echo Start Docker Desktop with Linux containers, then run this file again.
  pause
  exit /b 1
)
docker compose up -d --build --wait api
if errorlevel 1 goto failed
docker compose exec -T api python -c "from api.jobs import connect; print('configured' if connect().execute('SELECT 1 FROM admins LIMIT 1').fetchone() else 'setup')" | findstr /x "configured" >nul
if errorlevel 1 (
  echo Create your local admin account. Use at least 12 characters for the password.
  docker compose exec api python -m api.auth
  if errorlevel 1 goto failed
)
start "" "http://127.0.0.1:8780/admin"
echo Sign in to see automatic report sync. Keep Docker Desktop running.
pause
exit /b 0
:failed
echo Setup failed. Check the messages above.
pause
exit /b 1
