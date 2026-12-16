@echo off
setlocal
cd /d "%~dp0..\.." || exit /b 1
set "DOCMATCH_PROFILE=1"
set "DOCMATCH_PROFILE_DIR=%CD%\performance_reports"
call "%~dp0run_patcher.bat"
exit /b %ERRORLEVEL%
