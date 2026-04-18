' VBScript to run batch file silently (no visible window)
' Usage: wscript.exe run_daily_task.vbs

Set objShell = CreateObject("WScript.Shell")
' Run the batch file hidden (0 = hidden), wait for it to finish (True)
objShell.Run "cmd.exe /c run_daily_task.bat", 0, True
