@echo off
setlocal
set "PYTHONUTF8=1"
set "PYTHONIOENCODING=utf-8"
call "%~dp0scripts\qa\run_qa_183754.bat" tests/test_performance_183761.py tests/test_performance_183762.py tests/test_performance_183763.py tests/test_performance_183764.py %*
exit /b %ERRORLEVEL%
