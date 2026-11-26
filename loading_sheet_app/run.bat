@echo off
title Tamil Transport Loading Sheet Converter
echo ====================================================
echo Starting Loading Sheet Converter...
echo ====================================================
cd /d "%~dp0"
python -m streamlit run app_local.py
if %ERRORLEVEL% NEQ 0 (
    "C:\Users\empir\AppData\Local\Programs\Python\Python314\python.exe" -m streamlit run app_local.py
)
pause
