@echo off
REM Fix and re-create QuantPanel scheduled task
REM Run this script as Administrator

echo ============================================================
echo QuantPanel Task Fix Script
echo ============================================================
echo.

REM Delete existing task if exists
schtasks /Delete /TN "QuantPanel-Daily" /F 2>nul

REM Create new task with correct settings
schtasks /Create /TN "QuantPanel-Daily" /TR "wscript.exe \"F:\Project\quant-panel\run_daily_task.vbs\"" /SC WEEKLY /MO 1 /D MON,TUE,WED,THU,FRI /ST 15:10 /RU "%USERNAME%" /RL HIGHEST /F

if %ERRORLEVEL% EQU 0 (
    echo.
    echo ============================================================
    echo SUCCESS! Task created successfully.
    echo ============================================================
) else (
    echo.
    echo ============================================================
    echo FAILED. Error code: %ERRORLEVEL%
    echo ============================================================
)

pause
