@echo off
cd /d "%~dp0\..\.."
set PYTHONPATH=src
python -m pytest -q tests/test_workspace_context_1838399.py tests/test_workspace_drag_1838398.py tests/test_workspace_history_183838.py tests/test_workspace_toolbar_1838397.py tests/test_workspace_canvas_1838392.py tests/test_workspace_extraction_183833.py
pause
