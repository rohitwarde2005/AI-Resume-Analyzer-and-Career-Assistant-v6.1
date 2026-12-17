@echo off
cd /d "%~dp0"
echo AI Resume Analyzer and Career Assistant - Version 6
echo Ensure MongoDB Community Server is running and Compass is connected to localhost:27017.
where py >nul 2>nul
if errorlevel 1 (echo Install Python 3.11 or 3.12 from python.org first.& pause & exit /b 1)
if exist .venv\Scripts\python.exe goto install
py -3.12 -m venv .venv
if errorlevel 1 py -3.11 -m venv .venv
if errorlevel 1 goto error
:install
if not exist .env copy .env.example .env
.venv\Scripts\python.exe -m pip install -r requirements.txt
if errorlevel 1 goto error
echo Open http://localhost:3000/ after the server starts.
.venv\Scripts\python.exe app.py
if errorlevel 1 goto error
exit /b 0
:error
echo Setup or startup failed. Verify installed Python version, internet, MongoDB service and .env.
pause
exit /b 1
