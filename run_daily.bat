@echo off
REM Daily job-digest runner for Windows Task Scheduler.
REM %~dp0 = this file's folder, so it works no matter where it's invoked from.
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
"C:\Program Files\Python313\python.exe" "%~dp0run_daily.py" > "%~dp0run_daily.log" 2>&1
