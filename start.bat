@echo off
REM Starts the PatternScope dashboard and opens it in the browser.
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
start "" http://127.0.0.1:5050
python app.py
