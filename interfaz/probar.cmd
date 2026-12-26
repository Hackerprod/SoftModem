@echo off
setlocal
pushd "%~dp0" || exit /b 1
for /f "usebackq delims=" %%i in (`"%ProgramFiles(x86)%\Microsoft Visual Studio\Installer\vswhere.exe" -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath`) do set "vsroot=%%i"
if not defined vsroot goto fallo
call "%vsroot%\VC\Auxiliary\Build\vcvars64.bat" || goto fallo
cl /nologo /std:c11 /W4 /WX /I. /I"..\..\NoModem\components\lte_ue\include" contrato.c || goto fallo
contrato.exe || goto fallo
popd
exit /b 0
:fallo
popd
exit /b 1
