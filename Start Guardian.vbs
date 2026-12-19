Option Explicit

Dim files, shell, environment, folder, python, sourcePath, command
Set files = CreateObject("Scripting.FileSystemObject")
Set shell = CreateObject("WScript.Shell")
folder = files.GetParentFolderName(WScript.ScriptFullName)
python = files.BuildPath(folder, ".venv\Scripts\pythonw.exe")

If Not files.FileExists(python) Then
    MsgBox "Guardian's Python environment was not found. Please follow the setup steps in README.md.", vbExclamation, "Guardian"
    WScript.Quit 1
End If

shell.CurrentDirectory = folder
Set environment = shell.Environment("Process")
sourcePath = files.BuildPath(folder, "src")
If Len(environment("PYTHONPATH")) > 0 Then
    sourcePath = sourcePath & ";" & environment("PYTHONPATH")
End If
environment("PYTHONPATH") = sourcePath
command = Chr(34) & python & Chr(34) & " -m guardian"
shell.Run command, 1, False
