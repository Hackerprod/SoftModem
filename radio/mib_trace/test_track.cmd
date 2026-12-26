@echo off
setlocal
if not defined VSCMD_VER call "C:\Program Files (x86)\Microsoft Visual Studio\2022\BuildTools\Common7\Tools\VsDevCmd.bat" -arch=x64 >nul
if errorlevel 1 exit /b 1
cl /nologo /std:c11 /O2 /I"%~1" "%~dp0test_track.c" "%~dp0test_track_detectors.c" "%~1\synth.c" /Fe:test_track.exe && test_track.exe
