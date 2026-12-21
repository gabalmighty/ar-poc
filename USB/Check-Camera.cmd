@echo off
setlocal DisableDelayedExpansion
pushd "%~dp0.." || exit /b 1
set "launcher=Start-Mirror-Webcam.cmd"
if not exist "%launcher%" set "launcher=Start-Face-Webcam.cmd"
if not exist "%launcher%" (
  echo Missing %launcher%. Extract the complete folder first.
  popd
  pause
  exit /b 2
)
call "%launcher%" --usb-id 1B3F:2002 --usb-probe %*
set "rc=%errorlevel%"
popd
if "%~1"=="" pause
exit /b %rc%
