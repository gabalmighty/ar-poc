@echo off
setlocal DisableDelayedExpansion
pushd "%~dp0" || exit /b 1
if not exist "Start-Mirror.cmd" (
  echo Missing Start-Mirror.cmd. Extract the entire package into this folder.
  popd
  exit /b 2
)
call "Start-Mirror.cmd" %* --source webcam
set "rc=%errorlevel%"
popd
exit /b %rc%
