# -*- coding: utf-8 -*-
"""把 协议注册.vbs / 协议启动.vbs 重写为 UTF-16 LE（wscript 正确识别中文），
并用 winreg 直接写正确注册表值，验证最终结果。"""
import io, os, winreg

HERE = r"C:\Users\Administrator\Desktop\临时图片11\工作台\创作工作台_品牌规范版"
T = os.path.join(HERE, "_抓取工具")

reg_vbs = r'''Option Explicit
Dim ws, here
Set ws = CreateObject("WScript.Shell")
here = CreateObject("Scripting.FileSystemObject").GetParentFolderName(WScript.ScriptFullName)
ws.RegWrite "HKCU\Software\Classes\fangyuhelper\", "URL:fangyuhelper", "REG_SZ"
ws.RegWrite "HKCU\Software\Classes\fangyuhelper\URL Protocol", "", "REG_SZ"
ws.RegWrite "HKCU\Software\Classes\fangyuhelper\shell\open\command\", _
  "wscript.exe """ & here & "\协议启动.vbs"" ""%1""", "REG_SZ"
'''

start_vbs = r'''Option Explicit
Dim fso, ws, here, launcher, py, cmd, http
Set fso = CreateObject("Scripting.FileSystemObject")
Set ws  = CreateObject("WScript.Shell")
here = fso.GetParentFolderName(WScript.ScriptFullName)
launcher = here & "\启动服务_独立.py"

On Error Resume Next
Set http = CreateObject("MSXML2.XMLHTTP")
http.Open "GET", "http://127.0.0.1:18766/ping", False
http.Send
If http.Status <> 200 Then
  If fso.FileExists(launcher) Then
    py = "C:\Users\Administrator\.workbuddy\binaries\python\versions\3.13.12\python.exe"
    If Not fso.FileExists(py) Then py = "python.exe"
    cmd = """" & py & """ """ & launcher & """"
    ws.Run cmd, 0, False
  End If
End If
On Error GoTo 0
'''

for name, content in [("协议注册.vbs", reg_vbs), ("协议启动.vbs", start_vbs)]:
    p = os.path.join(T, name)
    with io.open(p, "w", encoding="utf-16") as f:
        f.write(content)
    # 校验 BOM
    with io.open(p, "rb") as f:
        head = f.read(2)
    print(name, "written, BOM:", head.hex())

# 直接用 winreg 写正确值（与 vbs RegWrite 等价）
vbs_path = os.path.join(T, "协议启动.vbs")
cmd_val = 'wscript.exe "%s" "%%1"' % vbs_path
winreg.SetValue(winreg.HKEY_CURRENT_USER, r"Software\Classes\fangyuhelper\shell\open\command", winreg.REG_SZ, cmd_val)
winreg.SetValueEx(winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Classes\fangyuhelper"), "URL Protocol", 0, winreg.REG_SZ, "")

k = winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Classes\fangyuhelper\shell\open\command")
final = winreg.QueryValueEx(k, "")[0]
print("FINAL_REG_VALUE:", final)
print("CORRECT:", "协议启动.vbs" in final and "鍗" not in final)
