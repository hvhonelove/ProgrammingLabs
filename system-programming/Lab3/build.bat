@echo off
cd /d "%~dp0"
windres -c 65001 resource.rc -O coff -o resource.res || exit /b 1
g++ -DUNICODE -D_UNICODE -O2 -Wall -Wextra main.cpp resource.res -o Lab3.exe -mwindows -lgdi32 -luser32 -static || exit /b 1
echo Build Lab3 complete.
