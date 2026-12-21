@echo off
setlocal DisableDelayedExpansion
pushd "%~dp0" || exit /b 1
if not exist "Start-Body.cmd" (
  echo Missing Start-Body.cmd. Extract the entire package into this folder.
  popd
  exit /b 2
)
call "Start-Body.cmd" %* --source webcam
set "rc=%errorlevel%"
popd
exit /b %rc%
