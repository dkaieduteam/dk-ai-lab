@echo off
rem Opens the install window (Install-Tools.ps1 in this folder): Python, Node.js, web-crawler tools. Only missing ones.
rem This file has no Korean on purpose (cmd.exe can misread Korean lines).
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0Install-Tools.ps1"
