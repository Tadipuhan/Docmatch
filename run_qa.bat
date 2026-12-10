@echo off
setlocal
call "%~dp0run_full_regression.bat" %*
exit /b %ERRORLEVEL%
