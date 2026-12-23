@echo off
cd /d "%~dp0"
if exist ".runtime\Scripts\python.exe" (
  set "PYTHON=.runtime\Scripts\python.exe"
) else if exist ".venv\Scripts\python.exe" (
  set "PYTHON=.venv\Scripts\python.exe"
) else (
  set "PYTHON=python"
)
if not exist "frontend\dist\index.html" (
  echo Frontend not built. Run npm install and npm run build in frontend first.
  pause
  exit /b 1
)
if not exist "backend\models\quantiles-national.joblib" (
  echo Model not trained. Run python -m backend.train first.
  pause
  exit /b 1
)
set "MPLCONFIGDIR=%CD%\.mpl-cache"
echo Starting the current SunShift backend. The actual URL will be shown below.
"%PYTHON%" -m backend.serve --host 127.0.0.1 --port 8000 --open-browser
pause
