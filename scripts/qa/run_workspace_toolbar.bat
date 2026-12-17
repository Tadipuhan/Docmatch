@echo off
setlocal
cd /d "%~dp0..\.." || exit /b 1
set "PY=python"
if exist ".venv-build\Scripts\python.exe" set "PY=.venv-build\Scripts\python.exe"
if exist ".venv\Scripts\python.exe" set "PY=.venv\Scripts\python.exe"
set "PYTHONPATH=%CD%\src;%PYTHONPATH%"
"%PY%" -c "import PySide6" || exit /b 1
"%PY%" -m pytest -q tests -k "workspace" -rs
exit /b %ERRORLEVEL%
