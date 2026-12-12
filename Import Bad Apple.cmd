@echo off
setlocal
if "%~1"=="" (
  echo Drop a local Bad Apple!! video file onto this launcher.
  pause
  exit /b 1
)
python "%~dp0build.py" --guest --video "%~1" --out "%~dp0private\FS32 Bad Apple"
if errorlevel 1 (
  pause
  exit /b 1
)
start "" "%~dp0private\FS32 Bad Apple.html"
