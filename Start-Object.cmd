@echo off
setlocal DisableDelayedExpansion
pushd "%~dp0" || goto patherror
set "PYTHONHOME="
set "PYTHONPATH="
set "PYTHONNOUSERSITE=1"
set "APP=.object\Scripts\python.exe"
if not exist "%APP%" (
  py -3.12 -I -c "import sys,struct;sys.exit(0 if sys.version_info[:2]==(3,12) and struct.calcsize('P')==8 else 1)"
  if errorlevel 1 goto pythonerror
  py -3.12 -I -m venv .object
  if errorlevel 1 goto fail
)
"%APP%" -I -c "import sys,struct;sys.exit(0 if sys.prefix!=sys.base_prefix and sys.version_info[:2]==(3,12) and struct.calcsize('P')==8 else 1)"
if errorlevel 1 goto pythonerror
"%APP%" -I -c "from importlib.metadata import version;import cv2,numpy,sys;sys.exit(0 if all(version(n)==v for n,v in (s.split('==') for s in open('requirements-object.txt').read().splitlines())) else 1)" 2>nul
if errorlevel 1 (
  echo Setting up the isolated Object environment...
  "%APP%" -I -m pip --isolated --require-virtualenv --disable-pip-version-check install --only-binary=:all: --force-reinstall -r requirements-object.txt
  if errorlevel 1 goto fail
)
"%APP%" object_detection.py %*
if errorlevel 1 goto fail
popd
exit /b 0
:pythonerror
echo Install Python 3.12 x64 with the Windows py launcher. See README for .object repair.
:fail
popd
echo Object demo stopped. Check README.md for setup and video troubleshooting.
pause
exit /b 1
:patherror
echo Cannot open the application directory. Extract the entire ZIP first.
pause
exit /b 1
