@echo off
setlocal
set "PYTHONUTF8=1"
set "PYTHONIOENCODING=utf-8"
call "%~dp0scripts\qa\run_qa_183754.bat" tests/test_performance_183761.py tests/test_performance_183762.py tests/test_performance_183763.py tests/test_performance_183764.py tests/test_annotation_layout_cache_18376413.py tests/test_incremental_rendering_18376414.py tests/test_memory_management_18376416.py tests/test_meratus_layout_1837641.py tests/test_meratus_selective_1837646.py tests/test_meratus_side_layout_1837642.py tests/test_render_resolution_18376415.py tests/test_swb_leader_styles_183764131.py tests/test_comparison_profiling_1837651.py tests/test_comparison_full_183765.py tests/test_final_stability_183766.py %*
exit /b %ERRORLEVEL%
