@echo off
REM Install Windows Task Scheduler for quant-panel daily task
REM Run this script as Administrator

echo ============================================================
echo Quant-Panel Daily Task Installer
echo ============================================================
echo.
echo This script will create a Windows Task Scheduler task to run
echo the quant-panel data collection every weekday at 15:10.
echo.
echo The task will:
echo   - Run on weekdays (Monday-Friday)
echo   - Check if today is a trading day
echo   - Collect account data and send email reports
echo   - Log all activities to logs\ folder
echo.
echo ============================================================
echo.

REM Get script directory
set SCRIPT_DIR=%~dp0
set TASK_NAME=QuantPanel-Daily
set TASK_TIME=15:10

echo Creating scheduled task: %TASK_NAME%
echo Trigger: Weekdays at %TASK_TIME%
echo Action: %SCRIPT_DIR%run_daily_task.vbs
echo.

REM Create the scheduled task
REM /SC WEEKLY = weekly schedule
REM /MO 1 = every 1 week
REM /D MON,TUE,WED,THU,FRI = Monday through Friday
REM /ST = start time
schtasks /Create /TN "%TASK_NAME%" /TR "wscript.exe \"%SCRIPT_DIR%run_daily_task.vbs\"" /SC WEEKLY /MO 1 /D MON,TUE,WED,THU,FRI /ST %TASK_TIME% /RU "%USERNAME%" /RL HIGHEST /F

if %ERRORLEVEL% EQU 0 (
    echo.
    echo ============================================================
    echo SUCCESS! Task created successfully.
    echo ============================================================
    echo.
    echo Task Name: %TASK_NAME%
    echo Schedule: Every weekday at %TASK_TIME%
    echo.
    echo To view or modify the task:
    echo   1. Open Task Scheduler (taskschd.msc)
    echo   2. Find "%TASK_NAME%" in the task list
    echo.
    echo To run manually:
    echo   schtasks /Run /TN "%TASK_NAME%"
    echo.
    echo To delete:
    echo   schtasks /Delete /TN "%TASK_NAME%" /F
    echo.
    echo ============================================================
) else (
    echo.
    echo ============================================================
    echo FAILED to create task. Error code: %ERRORLEVEL%
    echo ============================================================
    echo.
    echo Please run this script as Administrator.
    echo Right-click on this file and select "Run as administrator"
    echo.
)

pause
