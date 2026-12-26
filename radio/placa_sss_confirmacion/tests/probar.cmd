@call "C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\VC\Auxiliary\Build\vcvars64.bat" >nul
@set "src=%~dp0..\overlay\apps\cell_scan\main"
@cl /nologo /std:c11 /D_USE_MATH_DEFINES /O2 /I"%src%" /FI"%~dp0..\..\contraste_sf5\compat.h" "%~dp0quality.c" "%src%\pss.c" "%src%\sss.c" "%src%\synth.c" /Fe:quality.exe
@if errorlevel 1 exit /b 1
@quality.exe

