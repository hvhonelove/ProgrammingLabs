@echo off
cd /d "%~dp0"
g++ -DUNICODE -D_UNICODE -O2 -Wall -Wextra main.cpp -o Lab7.exe -mwindows -lgdi32 -luser32 -lcomdlg32 -lpsapi -static || exit /b 1
echo Build Lab7 complete.
