@echo off
setlocal
cd /d "%~dp0"
set "PYTHONPATH=%~dp0src"
python scripts\qa\benchmark_comparison_183765.py > comparison_benchmark_results.json
exit /b %ERRORLEVEL%
