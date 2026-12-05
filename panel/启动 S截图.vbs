' 隐藏启动 S截图（优先用构建产物，否则用开发环境）。
Option Explicit
Dim fso, shell, root, exe, py, entry
Set fso = CreateObject("Scripting.FileSystemObject")
Set shell = CreateObject("WScript.Shell")
root = fso.GetParentFolderName(fso.GetParentFolderName(WScript.ScriptFullName))
shell.CurrentDirectory = root

exe = fso.BuildPath(root, "dist\SShot\SShot.exe")
If Not fso.FileExists(exe) Then
    exe = fso.BuildPath(root, "dist\SShot.exe")
End If

If fso.FileExists(exe) Then
    shell.Run """" & exe & """", 0, False
Else
    py = fso.BuildPath(root, ".venv\Scripts\pythonw.exe")
    entry = fso.BuildPath(root, "SShot.pyw")
    If Not fso.FileExists(py) Or Not fso.FileExists(entry) Then
        MsgBox "未找到构建产物或开发环境。" & vbCrLf & _
               "请先运行 scripts\build.ps1，或创建 .venv 并安装依赖。", 16, "S截图"
        WScript.Quit 1
    End If
    shell.Run """" & py & """ """ & entry & """", 0, False
End If
