@echo off
cd /d "%~dp0"
windres -c 65001 client.rc -O coff -o client.res || exit /b 1
windres -c 65001 server.rc -O coff -o server.res || exit /b 1
gcc -std=c17 -x c -DUNICODE -D_UNICODE -O2 -Wall -Wextra client.cpp -x none client.res -o Client.exe -mwindows -lgdi32 -luser32 -lcomdlg32 -static || exit /b 1
gcc -std=c17 -x c -DUNICODE -D_UNICODE -O2 -Wall -Wextra server.cpp -x none server.res -o Server.exe -mwindows -lgdi32 -luser32 -static || exit /b 1
echo Build Lab6 complete.
