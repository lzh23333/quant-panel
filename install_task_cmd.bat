@echo off
chcp 65001 >nul

REM Check admin rights
net session >nul 2>&1
if %ERRORLEVEL% NEQ 0 (
    echo [ERROR] Please run as Administrator!
    echo Right-click this file - Run as administrator
    pause
    exit /b 1
)

echo Installing task...
schtasks /Delete /TN "QuantPanel-Daily" /F >nul 2>&1

schtasks /Create /TN "QuantPanel-Daily" /TR "cmd.exe /c cd /d F:\Project\quant-panel && python scheduler.py --daily" /SC WEEKLY /MO 1 /D MON,TUE,WED,THU,FRI /ST 15:10 /RU SYSTEM /RL HIGHEST /F

if %ERRORLEVEL% EQU 0 (
    echo [SUCCESS] Task created!
    schtasks /Query /TN "QuantPanel-Daily" /FO LIST | findstr "TaskName Status"
) else (
    echo.
    echo [FAILED] Error: %ERRORLEVEL%
)
pause
