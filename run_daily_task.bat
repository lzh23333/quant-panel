@echo off
REM Daily task script for quant-panel scheduler
REM Runs data collection and report generation

REM Change to script directory
cd /d "%~dp0"

REM Activate virtual environment and run scheduler
call venv\Scripts\activate.bat
python scheduler.py --daily
