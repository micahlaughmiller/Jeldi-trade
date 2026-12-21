@echo off
rem 2026-12-21: start the 0DTE bot every weekday at 08:25 (this PC's clock) and restart it if it dies before the hard stop.
rem Double-click, run from a Command Prompt, or point a Task Scheduler "at log on" entry at this file. Ctrl+C ONCE stops both.
rem Optional: run_daily.cmd --at 08:20
cd /d "%~dp0"
python run_daily.py %*
