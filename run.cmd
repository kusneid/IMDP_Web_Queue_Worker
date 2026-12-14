@echo off
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
  python -X utf8 -m web_queue_worker %*
) else (
  py -3 -X utf8 -m web_queue_worker %*
)
if errorlevel 1 pause
