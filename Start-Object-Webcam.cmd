@echo off
setlocal DisableDelayedExpansion
pushd "%~dp0" || exit /b 1
if not exist "Start-Object.cmd" (
  echo Missing Start-Object.cmd. Extract the entire package into this folder.
  popd
  exit /b 2
)
call "Start-Object.cmd" %* --source webcam
set "rc=%errorlevel%"
popd
exit /b %rc%
