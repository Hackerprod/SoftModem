@echo off
setlocal
pushd "%~dp0pruebas" || exit /b 1
set PYTHONDONTWRITEBYTECODE=1
for /f "usebackq delims=" %%i in (`"%ProgramFiles(x86)%\Microsoft Visual Studio\Installer\vswhere.exe" -latest -products * -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath`) do set "vsroot=%%i"
if not defined vsroot goto fallo
call "%vsroot%\VC\Auxiliary\Build\vcvars64.bat" >nul || goto fallo
python -B referencia.py || goto fallo
python -B -m unittest -q test_perfil || goto fallo
cl /nologo /std:c11 /W4 /WX /D_CRT_SECURE_NO_WARNINGS prueba.c ../aka.c ../aes128.c /Fe:prueba.exe || goto fallo
.\prueba.exe || goto fallo
popd
exit /b 0
:fallo
echo FALLO
popd
exit /b 1
