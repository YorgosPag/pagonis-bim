' Task Scheduler, every 1 minute (ENT-AFTO-02): runs tools\entoles_afto.ps1 (feeder + worker + Telegram queue) HIDDEN,
' without a console window, and waits. Argument: (0) the worker root folder (-Riza). This file stays ASCII.
Option Explicit
Dim fso, sh, riza
Set fso = CreateObject("Scripting.FileSystemObject")
If WScript.Arguments.Count < 1 Then WScript.Quit 2
If Not fso.FolderExists(WScript.Arguments(0)) Then WScript.Quit 2
riza = fso.GetParentFolderName(fso.GetParentFolderName(WScript.ScriptFullName))
Set sh = CreateObject("WScript.Shell")
sh.CurrentDirectory = riza
WScript.Quit sh.Run("powershell.exe -NoProfile -ExecutionPolicy Bypass -File """ & riza & "\tools\entoles_afto.ps1"" -Riza """ & WScript.Arguments(0) & """", 0, True)
