@echo off
cd /d "%~dp0"
if exist ".runtime\Scripts\python.exe" (
  set "PYTHON=.runtime\Scripts\python.exe"
) else (
  set "PYTHON=python"
)
"%PYTHON%" -m backend.release_check
if errorlevel 1 exit /b 1
call npm --prefix frontend run build
if errorlevel 1 exit /b 1
echo Release candidate built. Complete visual and acceptance review before distribution.
