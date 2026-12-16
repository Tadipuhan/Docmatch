@echo off
setlocal
cd /d "%~dp0..\.." || exit /b 1
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" docmatch.py
) else if exist ".venv-build\Scripts\python.exe" (
  ".venv-build\Scripts\python.exe" docmatch.py
) else (
  python docmatch.py
)
if errorlevel 1 (
  echo.
  echo [ERROR] DocMatch gagal dijalankan. Periksa dependensi Python yang sudah dipasang.
  pause
  exit /b 1
)
