@echo off
chcp 65001 >nul
python apk_builder.py
if errorlevel 1 pause
