@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  py -3.12 -m venv .venv
  if errorlevel 1 goto fail
)
if not exist ".venv\ready.txt" (
  .venv\Scripts\python.exe -m pip install --only-binary=:all: -r requirements.txt
  if errorlevel 1 goto fail
  .venv\Scripts\python.exe test_mirror.py
  if errorlevel 1 goto fail
  echo ready>.venv\ready.txt
)
.venv\Scripts\python.exe mirror.py %*
if errorlevel 1 goto fail
exit /b 0
:fail
echo Check README.md, 64-bit Python 3.12, the network and camera permissions.
pause
exit /b 1
