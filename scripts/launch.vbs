Option Explicit
Dim fso, sh, here, exe
Set fso = CreateObject("Scripting.FileSystemObject")
here = fso.GetParentFolderName(WScript.ScriptFullName)
Set sh = CreateObject("WScript.Shell")

' 优先启动已安装的版本，其次使用 dist 里的打包产物
exe = sh.ExpandEnvironmentStrings("%LOCALAPPDATA%") & "\Programs\HotCorners\HotCorners.exe"
If Not fso.FileExists(exe) Then exe = fso.BuildPath(fso.GetParentFolderName(here), "dist\HotCorners.exe")

If fso.FileExists(exe) Then
    sh.Run """" & exe & """", 0, False
Else
    MsgBox "找不到 HotCorners.exe，请先运行 scripts\build.py 完成打包。", 48, "触发角"
End If
