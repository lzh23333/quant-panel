@echo off
REM Daily task script for quant-panel scheduler
REM Runs data collection and report generation

REM Change to script directory
cd /d "%~dp0"

REM Run scheduler with system Python
python scheduler.py --daily
