@echo off
setlocal
cd /d "%~dp0..\.." || exit /b 1
set "PY=python"
if exist ".venv-build\Scripts\python.exe" set "PY=.venv-build\Scripts\python.exe"
if exist ".venv\Scripts\python.exe" set "PY=.venv\Scripts\python.exe"
"%PY%" scripts\qa\release_gate.py full_regression_results.xml
exit /b %ERRORLEVEL%
