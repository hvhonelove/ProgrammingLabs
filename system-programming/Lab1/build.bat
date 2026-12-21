@echo off
cd /d "%~dp0"
g++ -DUNICODE -D_UNICODE -O2 -Wall -Wextra main.cpp -o Lab1.exe -mwindows -lgdi32 -luser32 -static || exit /b 1
echo Build Lab1 complete.
