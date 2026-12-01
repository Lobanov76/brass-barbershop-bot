@echo off
cd /d "%~dp0"

set "PY=%LOCALAPPDATA%\Programs\Python\Python312\python.exe"
if not exist "%PY%" set "PY=py"

if not exist ".env" (
  copy ".env.example" ".env" >nul
  echo [!] File .env created. Put BOT_TOKEN and GEMINI_API_KEY into it, save, then run start.bat again.
  notepad ".env"
  pause
  exit /b
)

if not exist ".venv\Scripts\python.exe" (
  echo First run: installing libraries, wait about 1 minute...
  "%PY%" -m venv .venv
  ".venv\Scripts\python.exe" -m pip install -q --disable-pip-version-check -r requirements.txt
)

echo Starting bot... Close this window to stop it.
".venv\Scripts\python.exe" bot.py
pause
