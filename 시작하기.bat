@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo.
echo ============================================================
echo   모두의 AI 교실 - 쉬운 자동 설정 도우미를 시작합니다...
echo   브라우저 창이 자동으로 열립니다. (종료하려면 창을 닫으세요)
echo ============================================================
echo.
uv run academy setup-ui
if errorlevel 1 (
  echo.
  echo [오류] uv 또는 Python 환경을 확인해 주세요.
  pause
)
