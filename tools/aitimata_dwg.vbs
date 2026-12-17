' Task Scheduler, every 1 minute (SYMP-07 point 2): light check WITHOUT starting PowerShell. Only when the requests folder
' has a request (*.json) without its answer (<name><suffix>.json) does it run tools\aitimata_dwg.ps1, hidden, and wait.
' Arguments: (0) requests folder  (1) answer suffix (Greek text: passed as an argument, this file stays ASCII).
Option Explicit
Dim fso, sh, fakelos, kataliksi, f, vasi, ekkremei, riza
Set fso = CreateObject("Scripting.FileSystemObject")
fakelos = WScript.Arguments(0)
kataliksi = WScript.Arguments(1)
If Not fso.FolderExists(fakelos) Then WScript.Quit 0
ekkremei = False
For Each f In fso.GetFolder(fakelos).Files
  If LCase(fso.GetExtensionName(f.Name)) = "json" Then
    vasi = fso.GetBaseName(f.Name)
    If Right(vasi, Len(kataliksi)) <> kataliksi Then
      If Not fso.FileExists(fso.BuildPath(fakelos, vasi & kataliksi & ".json")) Then ekkremei = True
    End If
  End If
Next
If Not ekkremei Then WScript.Quit 0
riza = fso.GetParentFolderName(fso.GetParentFolderName(WScript.ScriptFullName))
Set sh = CreateObject("WScript.Shell")
sh.CurrentDirectory = riza
WScript.Quit sh.Run("powershell.exe -NoProfile -ExecutionPolicy Bypass -File """ & riza & "\tools\aitimata_dwg.ps1"" -Aitimata """ & fakelos & """", 0, True)
