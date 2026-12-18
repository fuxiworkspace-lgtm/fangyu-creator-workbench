@echo off
title Fangyu Grab Helper
cd /d "%~dp0"
set "TD=%~dp0_抓取工具"
if not exist "%TD%\启动助手核心.vbs" set "TD=%~dp0助手"
wscript.exe "%TD%\协议注册.vbs" >nul 2>&1
wscript.exe "%TD%\启动助手核心.vbs"
