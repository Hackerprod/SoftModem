@echo off
setlocal
pushd "%~dp0" || exit /b 1
set "vsroot="
for /f "usebackq delims=" %%i in (`"%ProgramFiles(x86)%\Microsoft Visual Studio\Installer\vswhere.exe" -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath`) do set "vsroot=%%i"
if not defined vsroot goto fallo
call "%vsroot%\VC\Auxiliary\Build\vcvars64.bat" >nul || goto fallo
if not exist build mkdir build || goto fallo
python extraer.py || goto fallo
cl /nologo /std:c11 /W4 /O2 /Gy /LD build\frame.c /Fo:build\ /Fe:build\frame.dll /link /OPT:REF /EXPORT:s3_lte_rrc_ul_information_transfer || goto fallo
python verificar.py || goto fallo
popd
exit /b 0
:fallo
popd
exit /b 1
