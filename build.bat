@echo off
chcp 65001 > nul
cd /d "%~dp0"

echo [1/3] PyInstaller 빌드 시작

".venv\Scripts\python.exe" -m PyInstaller --noconfirm --clean --onedir ^
  --name "실행" ^
  --collect-all imageio_ffmpeg ^
  app.py

if errorlevel 1 (
    echo 빌드 실패
    pause
    exit /b 1
)

echo [2/3] 배포 폴더 구성

set "DIST=dist\실행"
set "PACKAGE=dist\TJ노래방_인코더"

if exist "%PACKAGE%" rmdir /s /q "%PACKAGE%"
mkdir "%PACKAGE%"

xcopy "%DIST%\*" "%PACKAGE%\" /E /I /Y > nul

mkdir "%PACKAGE%\source"
mkdir "%PACKAGE%\done"
mkdir "%PACKAGE%\fonts"
mkdir "%PACKAGE%\cache"

copy /Y "cache\song.json" "%PACKAGE%\cache\song.json" > nul
xcopy "fonts\*" "%PACKAGE%\fonts\" /E /I /Y > nul

copy "사용법.txt" "%PACKAGE%\사용법.txt" > nul

echo [3/3] ZIP 압축

powershell -NoProfile -Command "Compress-Archive -Path '%PACKAGE%' -DestinationPath 'dist\TJ노래방_인코더.zip' -Force"

if errorlevel 1 (
    echo ZIP 생성 실패
    pause
    exit /b 1
)

echo.
echo 배포 완료: dist\내 프로그램.zip
pause