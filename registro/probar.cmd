@echo off
setlocal
pushd "%~dp0" || exit /b 1
set "vsroot="
for /f "usebackq delims=" %%i in (`"%ProgramFiles(x86)%\Microsoft Visual Studio\Installer\vswhere.exe" -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath`) do set "vsroot=%%i"
if not defined vsroot goto fallo
call "%vsroot%\VC\Auxiliary\Build\vcvars64.bat" >nul || goto fallo
if not exist build mkdir build || goto fallo
cl /nologo /std:c11 /W4 /WX /O2 /D_CRT_SECURE_NO_WARNINGS pruebas\prueba.c nas_ue.c nas_crypto.c ..\nas\nas_auth.c ..\autenticacion\aka.c ..\autenticacion\aes128.c /Fo:build\ /Fe:build\prueba.exe || goto fallo
build\prueba.exe pruebas\transcripcion.txt || goto fallo
popd
exit /b 0
:fallo
popd
exit /b 1
