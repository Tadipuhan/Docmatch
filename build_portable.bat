@echo off
call "%~dp0scripts\build\build_portable.bat" %*
exit /b %ERRORLEVEL%
