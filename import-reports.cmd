@echo off
setlocal
cd /d "%~dp0"
if not exist compose.yaml goto missing
if not exist saved-reports goto missing
if not exist scripts\import_saved_reports.py goto missing
where docker >nul 2>&1
if errorlevel 1 goto dockererror
for /f "delims=" %%i in ('docker compose ps -q api') do set "JARAI_CONTAINER=%%i"
if not defined JARAI_CONTAINER goto dockererror
set "JARAI_STAGE=/tmp/jarai-import-%RANDOM%-%RANDOM%"
docker compose exec -T api mkdir -p "%JARAI_STAGE%/reports"
if errorlevel 1 goto failed
docker cp "saved-reports\." "%JARAI_CONTAINER%:%JARAI_STAGE%/reports"
if errorlevel 1 goto failed
docker cp "scripts\import_saved_reports.py" "%JARAI_CONTAINER%:%JARAI_STAGE%/import.py"
if errorlevel 1 goto failed
docker compose exec -T api python "%JARAI_STAGE%/import.py" "%JARAI_STAGE%/reports"
if errorlevel 1 goto failed
docker compose exec -T api python -c "import shutil,sys; shutil.rmtree(sys.argv[1])" "%JARAI_STAGE%"
echo.
echo Reports imported. Refresh the admin dashboard in your browser.
echo Existing report folders and admin account were not overwritten.
pause
exit /b 0
:missing
echo Copy this file, the saved-reports folder and scripts\import_saved_reports.py into your EXISTING JarAI project folder.
pause
exit /b 1
:dockererror
echo Start Docker Desktop and start-admin.cmd in this project first.
pause
exit /b 1
:failed
echo Import failed. Read the error above. Existing reports were not overwritten.
pause
exit /b 1
