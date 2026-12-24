@echo off
rem Opens the font install window (Install-Font.ps1 in this folder): Source Han Sans K Normal, Medium, Bold for the current user.
rem This file has no Korean on purpose (cmd.exe can misread Korean lines).
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0Install-Font.ps1"
