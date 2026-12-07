@echo off
call "%~dp0scripts\qa\run_qa_183754.bat" tests/test_performance_183761.py %*
exit /b %ERRORLEVEL%
