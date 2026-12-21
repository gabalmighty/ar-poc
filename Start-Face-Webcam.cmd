@echo off
setlocal DisableDelayedExpansion
pushd "%~dp0" || exit /b 1
if not exist "Start-Face.cmd" (
  echo Missing Start-Face.cmd. Extract the entire package into this folder.
  popd
  exit /b 2
)
call "Start-Face.cmd" %* --source webcam
set "rc=%errorlevel%"
popd
exit /b %rc%
