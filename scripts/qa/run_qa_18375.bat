@echo off
setlocal
cd /d "%~dp0..\.."
set "PY=python"
if exist ".venv-build\Scripts\python.exe" set "PY=.venv-build\Scripts\python.exe"
if exist ".venv\Scripts\python.exe" set "PY=.venv\Scripts\python.exe"
if /I "%~1"=="full" (
    "%PY%" -m pytest -q -rs tests
    exit /b
)
"%PY%" -m pytest -q -rs tests/test_visual_regression_18375.py tests/test_msc_type3_183639.py tests/test_compact_right_callouts_18369.py tests/test_one_adaptive_183657.py tests/test_address_reservation_183656.py tests/test_right_address_183655.py tests/test_on_leader_only_183624.py tests/test_evergreen_leader_183654.py tests/test_resize_callouts_183629.py tests/test_selective_strike_183635.py tests/test_precise_strike_183636.py tests/test_template_multi_validation_18374.py tests/test_template_reusability_18373.py tests/test_template_detection_18372.py tests/test_functional_safety_18371.py tests/test_launcher_183658.py tests/test_template_foundation_183659.py tests/test_annotation_editor_183660.py tests/test_visual_field_183661.py tests/test_comparison_rules_183662.py tests/test_template_validation_183663.py tests/test_template_management_183664.py tests/test_full_integration_18370.py tests/test_stage1_selection_183613.py tests/test_matched_results_panel_18363.py tests/test_review_pdf_writer.py tests/test_auto_profile_183630.py tests/test_pl_si_ui_source_18360.py tests/test_responsive_workspace_18364.py
set "RESULT=%ERRORLEVEL%"
echo.
echo Exit code: %RESULT%. Periksa juga jumlah skipped; GUI belum teruji jika PySide6 tidak tersedia.
exit /b %RESULT%
