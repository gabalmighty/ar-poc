@echo off
setlocal
cd /d "%~dp0"
if not exist ".body\Scripts\python.exe" (
  py -3.12 -m venv .body
  if errorlevel 1 goto fail
)
if not exist ".body\ready.txt" (
  .body\Scripts\python.exe -m pip install --only-binary=:all: -r optional.txt
  if errorlevel 1 goto fail
  .body\Scripts\python.exe optional_models.py
  if errorlevel 1 goto fail
  .body\Scripts\python.exe test_mirror.py
  if errorlevel 1 goto fail
  echo ready>.body\ready.txt
)
.body\Scripts\python.exe mirror.py --coat --theme winter %*
if errorlevel 1 goto fail
exit /b 0
:fail
echo Check README.md and reachability of PyPI and Google model storage during setup.
pause
exit /b 1
