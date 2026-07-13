@echo off
title AI Operations Platform
echo.
echo   ========================================
echo     AI Operations Automation Platform
echo     http://localhost:8000
echo   ========================================
echo.
echo   Pages:
echo     /          Agent Playground
echo     /review    Human Review Queue
echo     /runs      Runs + Monitoring
echo     /architecture  Architecture Explorer
echo     /docs      Swagger API Docs
echo.
python -m uvicorn app.main:app --host 0.0.0.0 --port 8000
pause
