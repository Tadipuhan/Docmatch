@echo off
setlocal
cd /d "%~dp0..\.." || exit /b 1
set "PY=python"
if exist ".venv-build\Scripts\python.exe" set "PY=.venv-build\Scripts\python.exe"
if exist ".venv\Scripts\python.exe" set "PY=.venv\Scripts\python.exe"
"%PY%" -m pytest -q tests/test_workspace_layout_foundation_183839.py tests/test_workspace_history_183838.py tests/test_workspace_publish_183837.py tests/test_workspace_validation_183836.py tests/test_workspace_layout_183835.py tests/test_workspace_annotation_183834.py tests/test_workspace_extraction_183833.py tests/test_workspace_shared_183832.py tests/test_workspace_adaptive_1838311.py tests/test_workspace_foundation_183831.py tests/test_template_startup_18382102.py tests/test_publish_readiness_18382101.py tests/test_dual_mode_183825.py tests/test_selective_validation_183824.py
exit /b %ERRORLEVEL%
