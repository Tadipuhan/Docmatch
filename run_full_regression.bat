@echo off
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=1"
set "PYTHONIOENCODING=utf-8"
set "PY=python"
if exist ".venv-build\Scripts\python.exe" set "PY=.venv-build\Scripts\python.exe"
if exist ".venv\Scripts\python.exe" set "PY=.venv\Scripts\python.exe"
"%PY%" -m pytest -q -rs --junitxml=full_regression_results.xml tests %*
exit /b %ERRORLEVEL%
