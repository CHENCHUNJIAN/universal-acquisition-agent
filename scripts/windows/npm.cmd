@echo off
setlocal
set "BUNDLED_NODE=%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\dependencies\node\bin"
set "BUNDLED_PNPM=%USERPROFILE%\.cache\codex-runtimes\codex-primary-runtime\dependencies\bin\pnpm.cmd"
if exist "%BUNDLED_NODE%\node.exe" if exist "%BUNDLED_PNPM%" (
  set "PATH=%BUNDLED_NODE%;%PATH%"
  if /I "%~1"=="run" if /I "%~2"=="dev" (
    if "%~3"=="--" (
      call "%BUNDLED_PNPM%" run dev %4 %5 %6 %7 %8 %9
    ) else (
      call "%BUNDLED_PNPM%" run dev %3 %4 %5 %6 %7 %8 %9
    )
    exit /b %ERRORLEVEL%
  )
  if /I "%~1"=="run" if /I "%~2"=="start" (
    if "%~3"=="--" (
      call "%BUNDLED_PNPM%" run start %4 %5 %6 %7 %8 %9
    ) else (
      call "%BUNDLED_PNPM%" run start %3 %4 %5 %6 %7 %8 %9
    )
    exit /b %ERRORLEVEL%
  )
  call "%BUNDLED_PNPM%" %*
  exit /b %ERRORLEVEL%
)
if exist "%ProgramFiles%\nodejs\npm.cmd" (
  set "PATH=%ProgramFiles%\nodejs;%PATH%"
  call "%ProgramFiles%\nodejs\npm.cmd" %*
  exit /b %ERRORLEVEL%
)
if exist "%ProgramFiles(x86)%\nodejs\npm.cmd" (
  set "PATH=%ProgramFiles(x86)%\nodejs;%PATH%"
  call "%ProgramFiles(x86)%\nodejs\npm.cmd" %*
  exit /b %ERRORLEVEL%
)
echo npm was not found.
exit /b 1
