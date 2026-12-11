@echo off
chcp 65001 > nul
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo 가상환경을 찾을 수 없습니다.
    pause
    exit /b 1
)

".venv\Scripts\python.exe" cache.py

if errorlevel 1 (
    echo.
    echo 프로그램 실행 중 오류가 발생했습니다.
    pause
)