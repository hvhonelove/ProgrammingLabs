@echo off
cd /d "%~dp0"
g++ -DUNICODE -D_UNICODE -O2 -Wall -Wextra main_parent.cpp -o Lab5_Parent.exe -mwindows -lgdi32 -luser32 -static || exit /b 1
g++ -DUNICODE -D_UNICODE -O2 -Wall -Wextra main_child.cpp -o Lab5_Child.exe -mwindows -lgdi32 -luser32 -static || exit /b 1
echo Build Lab5 complete.
