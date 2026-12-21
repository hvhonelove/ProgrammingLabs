#include <stdbool.h>
#include <wchar.h>
#include <string.h>
#ifndef UNICODE
#define UNICODE
#endif
#ifndef _UNICODE
#define _UNICODE
#endif

#include <windows.h>
#include <commdlg.h>
#include <stdio.h>
#include <stdlib.h>
#include <time.h>
#include "resource.h"

#define N 8

static HINSTANCE           g_hInst       = NULL;
static PROCESS_INFORMATION g_serverPI    = {0};
static bool                g_serverAlive = false;
static HANDLE              g_hPipeRead   = NULL;
static HANDLE              g_hPipeWrite  = NULL;

static int  g_matOrig[N][N]   = {0};
static int  g_matResult[N][N] = {0};
static bool g_hasOrig         = false;
static bool g_hasResult       = false;

static HBITMAP g_hBitmap   = NULL;
static BITMAP  g_bmpInfo   = {0};
static bool    g_showBmp   = false;
static wchar_t g_status[256] = L"Готов к работе. Запустите сервер и сформируйте матрицу 8x8.";

LRESULT CALLBACK ClientWndProc(HWND hWnd, UINT msg, WPARAM wParam, LPARAM lParam);

static void DrawMatrix(HDC hdc, const wchar_t* title, const int mat[N][N], int x0, int y0) {
    SetBkMode(hdc, TRANSPARENT);
    SetTextColor(hdc, RGB(20, 40, 85));
    TextOutW(hdc, x0, y0, title, (int)wcslen(title));

    SetTextColor(hdc, RGB(25, 25, 25));
    wchar_t cell[16];
    for (int i = 0; i < N; ++i) {
        for (int j = 0; j < N; ++j) {
            swprintf(cell, 16, L"%3d", mat[i][j]);
            TextOutW(hdc, x0 + j * 34, y0 + 24 + i * 22, cell, (int)wcslen(cell));
        }
    }
}

int WINAPI WinMain(HINSTANCE hInstance, HINSTANCE hPrevInstance, LPSTR lpCmdLine, int nCmdShow) {
    (void)hPrevInstance;
    (void)lpCmdLine;

    g_hInst = hInstance;
    const wchar_t className[] = L"Lab6Var4ClientClass";

    WNDCLASSW wc = {0};
    wc.lpszClassName = className;
    wc.hInstance     = hInstance;
    wc.lpfnWndProc   = ClientWndProc;
    wc.hCursor       = LoadCursorW(NULL, IDC_ARROW);
    wc.hIcon         = LoadIconW(NULL, IDI_APPLICATION);
    wc.lpszMenuName  = NULL;
    wc.hbrBackground = (HBRUSH)(COLOR_WINDOW + 1);
    wc.style         = CS_HREDRAW | CS_VREDRAW;

    if (!RegisterClassW(&wc)) {
        return 1;
    }

    HMENU hMenu = LoadMenuW(hInstance, MAKEINTRESOURCEW(IDR_MENU_CLIENT));
    HWND hWnd = CreateWindowW(
        className,
        L"ЛР №6 (Вариант 4) — Клиент (WM_COPYDATA -> Анонимный канал, BMP отложенно)",
        WS_OVERLAPPEDWINDOW,
        60, 80, 680, 470,
        NULL, hMenu, hInstance, NULL
    );

    if (!hWnd) {
        return 2;
    }

    ShowWindow(hWnd, nCmdShow);
    UpdateWindow(hWnd);

    MSG msg;
    while (GetMessageW(&msg, NULL, 0, 0) > 0) {
        TranslateMessage(&msg);
        DispatchMessageW(&msg);
    }

    return (int)msg.wParam;
}

LRESULT CALLBACK ClientWndProc(HWND hWnd, UINT msg, WPARAM wParam, LPARAM lParam) {
    switch (msg) {
        case WM_CREATE:
            srand((unsigned int)time(NULL));
            g_hBitmap = LoadBitmapW(g_hInst, MAKEINTRESOURCEW(IDB_BITMAP1));
            if (g_hBitmap) {
                GetObjectW(g_hBitmap, sizeof(BITMAP), &g_bmpInfo);
            }
            return 0;

        case WM_COMMAND: {
            switch (LOWORD(wParam)) {
                case ID_SERVER_LOAD: {
                    if (g_serverAlive && WaitForSingleObject(g_serverPI.hProcess, 0) == WAIT_OBJECT_0) {
                        CloseHandle(g_serverPI.hThread);
                        CloseHandle(g_serverPI.hProcess);
                        g_serverAlive = false;
                    }
                    if (g_serverAlive || FindWindowW(L"Lab6Var4ServerClass", NULL) != NULL) {
                        MessageBoxW(hWnd, L"Сервер уже запущен.", L"Информация", MB_OK | MB_ICONINFORMATION);
                        break;
                    }

                    wchar_t filePath[MAX_PATH] = L"";
                    OPENFILENAMEW ofn = {0};
                    ofn.lStructSize = sizeof(ofn);
                    ofn.hwndOwner   = hWnd;
                    ofn.lpstrFilter = L"Исполняемые файлы (*.exe)\0*.exe\0Все файлы (*.*)\0*.*\0";
                    ofn.lpstrFile   = filePath;
                    ofn.nMaxFile    = MAX_PATH;
                    ofn.Flags       = OFN_FILEMUSTEXIST | OFN_PATHMUSTEXIST;
                    ofn.lpstrTitle  = L"Выберите исполняемый файл сервера (Server.exe)";

                    if (!GetOpenFileNameW(&ofn)) {
                        break;
                    }

                    // Создаём анонимный канал для обратной передачи данных (Сервер -> Клиент)
                    if (g_hPipeRead)  { CloseHandle(g_hPipeRead);  g_hPipeRead  = NULL; }
                    if (g_hPipeWrite) { CloseHandle(g_hPipeWrite); g_hPipeWrite = NULL; }

                    SECURITY_ATTRIBUTES sa = {0};
                    sa.nLength        = sizeof(sa);
                    sa.bInheritHandle = TRUE;

                    if (!CreatePipe(&g_hPipeRead, &g_hPipeWrite, &sa, 4096)) {
                        MessageBoxW(hWnd, L"Не удалось создать анонимный канал.", L"Ошибка", MB_ICONERROR | MB_OK);
                        break;
                    }
                    // Дескриптор чтения остаётся только у клиента
                    if (!SetHandleInformation(g_hPipeRead, HANDLE_FLAG_INHERIT, 0)) {
                        CloseHandle(g_hPipeRead);
                        CloseHandle(g_hPipeWrite);
                        g_hPipeRead = g_hPipeWrite = NULL;
                        MessageBoxW(hWnd, L"Ошибка настройки канала.", L"IPC", MB_ICONERROR);
                        break;
                    }

                    wchar_t cmdLine[MAX_PATH + 64];
                    swprintf(cmdLine, MAX_PATH + 64, L"\"%ls\" %llu",
                             filePath, (unsigned long long)(UINT_PTR)g_hPipeWrite);

                    STARTUPINFOW si = {0};
                    si.cb = sizeof(si);
                    ZeroMemory(&g_serverPI, sizeof(g_serverPI));

                    if (CreateProcessW(NULL, cmdLine, NULL, NULL, TRUE, 0, NULL, NULL, &si, &g_serverPI)) {
                        CloseHandle(g_hPipeWrite);
                        g_hPipeWrite = NULL;
                        g_serverAlive = true;
                        swprintf(g_status, 256, L"Сервер запущен. Анонимный канал создан.");
                        InvalidateRect(hWnd, NULL, TRUE);
                    } else {
                        CloseHandle(g_hPipeRead);  g_hPipeRead  = NULL;
                        CloseHandle(g_hPipeWrite); g_hPipeWrite = NULL;
                        MessageBoxW(hWnd, L"Не удалось запустить процесс сервера.", L"Ошибка", MB_ICONERROR | MB_OK);
                    }
                    break;
                }

                case ID_SERVER_UNLOAD: {
                    HWND hSrv = FindWindowW(L"Lab6Var4ServerClass", NULL);
                    DWORD pid = 0;
                    if (hSrv && g_serverAlive && GetWindowThreadProcessId(hSrv, &pid)
                        && pid == g_serverPI.dwProcessId) {
                        PostMessageW(hSrv, WM_CLOSE, 0, 0);
                        swprintf(g_status, 256, L"Серверу отправлена команда завершения.");
                        InvalidateRect(hWnd, NULL, TRUE);
                    } else {
                        MessageBoxW(hWnd, L"Сервер не запущен.", L"Информация", MB_OK | MB_ICONINFORMATION);
                    }
                    break;
                }

                case ID_CREATE_MATRIX: {
                    for (int i = 0; i < N; ++i) {
                        for (int j = 0; j < N; ++j) {
                            g_matOrig[i][j] = (rand() % 19) - 9; // [-9; 9]
                        }
                    }
                    g_hasOrig   = true;
                    g_hasResult = false;
                    swprintf(g_status, 256, L"Сформирована случайная матрица 8x8 (элементы от -9 до 9).");
                    InvalidateRect(hWnd, NULL, TRUE);
                    break;
                }

                case ID_EXCHANGE_IPC: {
                    if (!g_hasOrig) {
                        MessageBoxW(hWnd, L"Сначала сформируйте исходную матрицу.", L"Внимание", MB_OK | MB_ICONWARNING);
                        break;
                    }
                    HWND hSrv = FindWindowW(L"Lab6Var4ServerClass", NULL);
                    DWORD pid = 0;
                    if (!hSrv || !g_hPipeRead || !g_serverAlive ||
                        !GetWindowThreadProcessId(hSrv, &pid) || pid != g_serverPI.dwProcessId) {
                        MessageBoxW(hWnd, L"Сервер не запущен или анонимный канал не создан.", L"Ошибка", MB_OK | MB_ICONERROR);
                        break;
                    }

                    // 1. Прямая передача матрицы серверу через WM_COPYDATA
                    COPYDATASTRUCT cds = {0};
                    cds.dwData = 1;
                    cds.cbData = sizeof(g_matOrig);
                    cds.lpData = g_matOrig;

                    DWORD_PTR srvRes = 0;
                    DWORD available = 0;
                    g_hasResult = false;
                    InvalidateRect(hWnd, NULL, TRUE);
                    if (!SendMessageTimeoutW(hSrv, WM_COPYDATA, (WPARAM)hWnd, (LPARAM)&cds,
                                            SMTO_ABORTIFHUNG | SMTO_BLOCK, 3000, &srvRes)
                        || !srvRes || !PeekNamedPipe(g_hPipeRead, NULL, 0, NULL, &available, NULL)
                        || available != sizeof(g_matResult)) {
                        CloseHandle(g_hPipeRead);
                        g_hPipeRead = NULL;
                        MessageBoxW(hWnd, L"Нет корректного ответа. Перезапустите сервер.", L"Ошибка IPC", MB_OK | MB_ICONERROR);
                        break;
                    }

                    // 2. Обратная передача преобразованной матрицы через анонимный канал
                    DWORD bytesRead = 0;
                    if (ReadFile(g_hPipeRead, g_matResult, sizeof(g_matResult), &bytesRead, NULL)
                        && bytesRead == sizeof(g_matResult)) {
                        g_hasResult = true;
                        swprintf(g_status, 256,
                                 L"Матрица передана через WM_COPYDATA и получена обратно через анонимный канал.");
                        InvalidateRect(hWnd, NULL, TRUE);
                    } else {
                        MessageBoxW(hWnd, L"Ошибка чтения ответа из анонимного канала.", L"Ошибка IPC", MB_OK | MB_ICONERROR);
                    }
                    break;
                }

                case ID_SHOW_BMP:
                    g_showBmp = true;
                    swprintf(g_status, 256, L"Рисунок BMP отображён в окне клиента.");
                    InvalidateRect(hWnd, NULL, TRUE);
                    break;

                case ID_COPY_DELAYED:
                    if (!g_hBitmap) {
                        MessageBoxW(hWnd, L"Ресурс BMP не загружен.", L"Ошибка", MB_OK | MB_ICONERROR);
                        break;
                    }
                    // Отложенная передача (Delayed Rendering): вместо HBITMAP передаём NULL
                    if (OpenClipboard(hWnd)) {
                        if (!EmptyClipboard()) {
                            CloseClipboard();
                            MessageBoxW(hWnd, L"Не удалось очистить буфер.", L"BMP", MB_ICONERROR);
                            break;
                        }
                        SetClipboardData(CF_BITMAP, NULL);
                        BOOL ready = GetClipboardOwner() == hWnd && IsClipboardFormatAvailable(CF_BITMAP);
                        CloseClipboard();
                        if (!ready) {
                            MessageBoxW(hWnd, L"Не удалось объявить формат BMP.", L"BMP", MB_ICONERROR);
                            break;
                        }
                        g_showBmp = true;
                        swprintf(g_status, 256,
                                 L"Объявлена отложенная передача CF_BITMAP (NULL). Данные будут сформированы по WM_RENDERFORMAT.");
                        InvalidateRect(hWnd, NULL, TRUE);
                    } else MessageBoxW(hWnd, L"Буфер обмена занят.", L"BMP", MB_ICONERROR);
                    break;

                case ID_EXIT:
                    DestroyWindow(hWnd);
                    break;
            }
            return 0;
        }

        // Отложенная генерация данных при запросе из буфера обмена (Сервером)
        case WM_RENDERFORMAT:
            if (wParam == CF_BITMAP && g_hBitmap != NULL) {
                HBITMAP hCopy = (HBITMAP)CopyImage(g_hBitmap, IMAGE_BITMAP, 0, 0, 0);
                if (hCopy) {
                    if (!SetClipboardData(CF_BITMAP, hCopy)) {
                        DeleteObject(hCopy);
                        return 0;
                    }
                    swprintf(g_status, 256, L"WM_RENDERFORMAT: рисунок BMP сформирован и передан по запросу.");
                    InvalidateRect(hWnd, NULL, TRUE);
                }
            }
            return 0;

        // Обязательная выгрузка данных при закрытии клиента, если он владеет буфером
        case WM_RENDERALLFORMATS:
            if (g_hBitmap != NULL && OpenClipboard(hWnd)) {
                if (GetClipboardOwner() == hWnd) {
                    HBITMAP hCopy = (HBITMAP)CopyImage(g_hBitmap, IMAGE_BITMAP, 0, 0, 0);
                    if (hCopy && !SetClipboardData(CF_BITMAP, hCopy)) DeleteObject(hCopy);
                }
                CloseClipboard();
            }
            return 0;

        case WM_PAINT: {
            PAINTSTRUCT ps;
            HDC hdc = BeginPaint(hWnd, &ps);

            HFONT hFont = CreateFontW(16, 0, 0, 0, FW_NORMAL, FALSE, FALSE, FALSE,
                                      DEFAULT_CHARSET, OUT_DEFAULT_PRECIS, CLIP_DEFAULT_PRECIS,
                                      CLEARTYPE_QUALITY, FIXED_PITCH | FF_MODERN, L"Consolas");
            HFONT oldFont = (HFONT)SelectObject(hdc, hFont);

            SetBkMode(hdc, TRANSPARENT);
            SetTextColor(hdc, RGB(35, 95, 45));
            TextOutW(hdc, 16, 12, g_status, (int)wcslen(g_status));

            if (g_hasOrig) {
                DrawMatrix(hdc, L"Исходная матрица B (8x8):", g_matOrig, 16, 44);
            }
            if (g_hasResult) {
                DrawMatrix(hdc, L"Преобразованная матрица B' (8x8):", g_matResult, 336, 44);
            }

            if (g_showBmp && g_hBitmap != NULL) {
                HDC hdcMem = CreateCompatibleDC(hdc);
                HBITMAP oldBmp = (HBITMAP)SelectObject(hdcMem, g_hBitmap);
                SetTextColor(hdc, RGB(20, 40, 85));
                TextOutW(hdc, 16, 254, L"Рисунок BMP (клиент):", 21);
                BitBlt(hdc, 16, 276, g_bmpInfo.bmWidth, g_bmpInfo.bmHeight, hdcMem, 0, 0, SRCCOPY);
                SelectObject(hdcMem, oldBmp);
                DeleteDC(hdcMem);
            }

            SelectObject(hdc, oldFont);
            DeleteObject(hFont);
            EndPaint(hWnd, &ps);
            return 0;
        }

        case WM_NCDESTROY:
            if (g_hBitmap) DeleteObject(g_hBitmap);
            return DefWindowProcW(hWnd, msg, wParam, lParam);

        case WM_DESTROY:
            if (g_hPipeRead)  { CloseHandle(g_hPipeRead);     g_hPipeRead  = NULL; }
            if (g_hPipeWrite) { CloseHandle(g_hPipeWrite);    g_hPipeWrite = NULL; }
            if (g_serverAlive) {
                CloseHandle(g_serverPI.hThread);
                CloseHandle(g_serverPI.hProcess);
                g_serverAlive = false;
            }
            PostQuitMessage(0);
            return 0;
    }

    return DefWindowProcW(hWnd, msg, wParam, lParam);
}
