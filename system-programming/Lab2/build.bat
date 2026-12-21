@echo off
cd /d "%~dp0"
g++ -DUNICODE -D_UNICODE -O2 -Wall -Wextra printer.cpp main.cpp -o Lab2.exe -mwindows -lgdi32 -luser32 -static || exit /b 1
echo Build Lab2 complete.
