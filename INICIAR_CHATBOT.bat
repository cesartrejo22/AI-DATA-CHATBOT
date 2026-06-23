@echo off

cd /d "%~dp0"

call venv\Scripts\activate

start "" cmd /k "python -m uvicorn backend.main:app --reload"

timeout /t 5 > nul

start "" frontend\index.html