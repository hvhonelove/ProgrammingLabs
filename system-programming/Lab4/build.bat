@echo off
cd /d "%~dp0"
windres -c 65001 resource_main.rc -O coff -o resource_main.res || exit /b 1
windres -c 65001 resource_dialog.rc -O coff -o resource_dialog.res || exit /b 1
g++ -DUNICODE -D_UNICODE -O2 -Wall -Wextra -shared dll_graphic.cpp -o dll_graphic.dll -lgdi32 -luser32 -static -Wl,--kill-at || exit /b 1
g++ -DUNICODE -D_UNICODE -O2 -Wall -Wextra -shared dll_dialog.cpp resource_dialog.res -o dll_dialog.dll -lgdi32 -luser32 -static -Wl,--kill-at || exit /b 1
g++ -DUNICODE -D_UNICODE -O2 -Wall -Wextra main.cpp resource_main.res -o Lab4.exe -mwindows -lgdi32 -luser32 -static || exit /b 1
echo Build Lab4 complete.
