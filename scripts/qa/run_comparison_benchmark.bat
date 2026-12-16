@echo off
setlocal
cd /d "%~dp0..\.." || exit /b 1
set "PYTHONPATH=%CD%\src"
python scripts\qa\benchmark_comparison_183765.py > comparison_benchmark_results.json
exit /b %ERRORLEVEL%
