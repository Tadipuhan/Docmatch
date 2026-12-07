@echo off
setlocal
cd /d "%~dp0..\.."
set "PY=python"
if exist ".venv-build\Scripts\python.exe" set "PY=.venv-build\Scripts\python.exe"
if exist ".venv\Scripts\python.exe" set "PY=.venv\Scripts\python.exe"
"%PY%" -m pytest -q -rs tests/test_compact_inspection_183751.py tests/test_wizard_header_height_18359.py tests/test_responsive_workspace_18364.py tests/test_ui_layout_state.py tests/test_matched_results_panel_18363.py tests/test_pl_si_ui_source_18360.py tests/test_functional_safety_18371.py tests/test_launcher_183658.py tests/test_stage1_selection_183613.py
exit /b %ERRORLEVEL%
