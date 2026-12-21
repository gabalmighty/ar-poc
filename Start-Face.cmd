@echo off
setlocal DisableDelayedExpansion
pushd "%~dp0" || exit /b 1
set "PYTHONHOME="
set "PYTHONPATH="
set "PYTHONNOUSERSITE=1"
set "APP=.staff\Scripts\python.exe"
if not exist "%APP%" (
  py -3.12 -I -m venv .staff
  if errorlevel 1 goto fail
)
"%APP%" -I -c "import sys,struct;sys.exit(0 if sys.prefix!=sys.base_prefix and sys.version_info[:2]==(3,12) and struct.calcsize('P')==8 else 1)"
if errorlevel 1 goto fail
"%APP%" -I -c "from importlib.metadata import version;import cv2,numpy,sys;sys.exit(0 if all(version(n)==v for n,v in (s.split('==') for s in open('requirements-object.txt').read().splitlines())) else 1)" 2>nul
if errorlevel 1 (
  "%APP%" -I -m pip --isolated --require-virtualenv --disable-pip-version-check install --only-binary=:all: --force-reinstall -r requirements-object.txt
  if errorlevel 1 goto fail
)
"%APP%" staff_face.py %*
set "rc=%errorlevel%"
popd
exit /b %rc%
:fail
echo Check Python 3.12 x64, Windows py launcher, writable folder and PyPI. See STAFF.md.
popd
exit /b 1
