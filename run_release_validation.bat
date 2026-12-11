@echo off
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=1"
set "QT_QPA_PLATFORM=offscreen"
set "PY=python"
if exist ".venv-build\Scripts\python.exe" set "PY=.venv-build\Scripts\python.exe"
if exist ".venv\Scripts\python.exe" set "PY=.venv\Scripts\python.exe"
"%PY%" -m pytest -q -rs -k "183768 or template_validation or template_multi_validation or template_reusability" --junitxml=release_validation_results.xml tests
exit /b %ERRORLEVEL%
