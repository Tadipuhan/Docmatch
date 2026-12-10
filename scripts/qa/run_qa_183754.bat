@echo off
setlocal
set "PYTHONUTF8=1"
set "PYTHONIOENCODING=utf-8"
cd /d "%~dp0..\.."
set "PY=python"
if exist ".venv-build\Scripts\python.exe" set "PY=.venv-build\Scripts\python.exe"
if exist ".venv\Scripts\python.exe" set "PY=.venv\Scripts\python.exe"
"%PY%" -m pytest -q -rs --junitxml=curated_regression_results.xml tests/test_template_ui_patcher_183753.py tests/test_custom_shipping_183752.py tests/test_template_foundation_183659.py tests/test_annotation_editor_183660.py tests/test_visual_field_183661.py tests/test_comparison_rules_183662.py tests/test_template_validation_183663.py tests/test_template_management_183664.py tests/test_full_integration_18370.py tests/test_functional_safety_18371.py tests/test_template_detection_18372.py tests/test_template_reusability_18373.py tests/test_template_multi_validation_18374.py tests/test_compact_inspection_183751.py tests/test_wizard_header_height_18359.py tests/test_responsive_workspace_18364.py tests/test_ui_layout_state.py tests/test_matched_results_panel_18363.py tests/test_pl_si_ui_source_18360.py tests/test_launcher_183658.py tests/test_stage1_selection_183613.py tests/test_project_structure_183754.py %*
exit /b %ERRORLEVEL%
