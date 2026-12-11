
@echo off
chcp 65001 > nul
setlocal

:: 프로젝트 루트로 이동
cd /d "%~dp0"

:: ZIP 파일 경로
set "ZIP=dist\TJ노래방_인코더.zip"

:: ZIP 존재 여부 확인
if not exist "%ZIP%" (
    echo [ERROR] ZIP 파일을 찾을 수 없습니다: %ZIP%
    pause
    exit /b 1
)

:: GitHub CLI 설치 확인
where gh > nul 2>&1
if errorlevel 1 (
    echo [ERROR] GitHub CLI를 찾을 수 없습니다.
    pause
    exit /b 1
)

:: 로그인 확인
gh auth status > nul 2>&1
if errorlevel 1 (
    echo [ERROR] GitHub 로그인이 필요합니다.
    gh auth login
    if errorlevel 1 exit /b 1
)

:: 버전 입력
echo.
set /p "VERSION=배포할 버전 입력 (예: v1.0.1): "

if not defined VERSION (
    echo [ERROR] 버전을 입력해주세요.
    pause
    exit /b 1
)

:: v 접두사 자동 추가
if /I not "%VERSION:~0,1%"=="v" set "VERSION=v%VERSION%"

echo.
echo ========================================
echo  TJ 노래방 인코더 배포
echo  버전: %VERSION%
echo ========================================
echo.

:: GitHub Release 생성 및 ZIP 업로드
gh release create "%VERSION%" "%ZIP%" ^
    --title "TJ 노래방 인코더 %VERSION%" ^
    --generate-notes

if errorlevel 1 (
    echo.
    echo [ERROR] 배포 실패
    pause
    exit /b 1
)

echo.
echo [SUCCESS] 배포 완료!
echo https://github.com/sisu-01/TJ_Youtube_uploader/releases
echo.
pause
