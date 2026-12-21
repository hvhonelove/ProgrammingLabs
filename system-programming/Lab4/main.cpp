#ifndef UNICODE
#define UNICODE
#endif
#ifndef _UNICODE
#define _UNICODE
#endif

#include <windows.h>
#include "resource.h"
#include <cstring>

template<class Fn> static Fn Resolve(HMODULE module, const char* name) {
    FARPROC addr = GetProcAddress(module, name);
    static_assert(sizeof(Fn) == sizeof(addr), "ABI");
    Fn result;
    std::memcpy(&result, &addr, sizeof(result));
    return result;
}

typedef void (CALLBACK* pFnGraph)(HWND, HDC, double, double);
typedef void (CALLBACK* pFnDialog)(double*, double*);

static double g_Xmin = -10.0;
static double g_Xmax =  10.0;

LRESULT CALLBACK MainWndProc(HWND hWnd, UINT msg, WPARAM wParam, LPARAM lParam);

static void OpenDialogViaDll(HWND hWnd, HMODULE& hDllDialog, pFnDialog& pfnDialog, bool& dialogLoadFailed) {
    if (dialogLoadFailed) {
        return;
    }

    // Явная загрузка второй DLL при первом обращении к блоку диалога
    if (hDllDialog == NULL) {
        hDllDialog = LoadLibraryW(L"dll_dialog.dll");
        if (hDllDialog == NULL) {
            MessageBoxW(hWnd,
                        L"Не удалось загрузить библиотеку dll_dialog.dll.\nПункт меню будет заблокирован.",
                        L"Ошибка DLL", MB_ICONWARNING | MB_OK);
            EnableMenuItem(GetMenu(hWnd), ID_INPUT, MF_BYCOMMAND | MF_GRAYED);
            DrawMenuBar(hWnd);
            dialogLoadFailed = true;
            return;
        }

        pfnDialog = Resolve<pFnDialog>(hDllDialog, "ShowDialog");
        if (pfnDialog == NULL) {
            MessageBoxW(hWnd,
                        L"Не удалось получить адрес функции ShowDialog из dll_dialog.dll.\nПункт меню будет заблокирован.",
                        L"Ошибка DLL", MB_ICONWARNING | MB_OK);
            FreeLibrary(hDllDialog);
            hDllDialog = NULL;
            EnableMenuItem(GetMenu(hWnd), ID_INPUT, MF_BYCOMMAND | MF_GRAYED);
            DrawMenuBar(hWnd);
            dialogLoadFailed = true;
            return;
        }
    }

    if (pfnDialog != NULL) {
        pfnDialog(&g_Xmin, &g_Xmax);
        InvalidateRect(hWnd, NULL, TRUE);
    }
}

int WINAPI WinMain(HINSTANCE hInstance, HINSTANCE hPrevInstance, LPSTR lpCmdLine, int nCmdShow) {
    (void)hPrevInstance;
    (void)lpCmdLine;

    const wchar_t className[] = L"Lab4DllGraphWindow";

    WNDCLASSW wc = {};
    wc.lpszClassName = className;
    wc.hInstance     = hInstance;
    wc.lpfnWndProc   = MainWndProc;
    wc.hCursor       = LoadCursorW(NULL, IDC_ARROW);
    wc.hIcon         = LoadIconW(NULL, IDI_APPLICATION);
    wc.lpszMenuName  = NULL;
    wc.hbrBackground = (HBRUSH)(COLOR_WINDOW + 1);
    wc.style         = CS_HREDRAW | CS_VREDRAW;

    if (!RegisterClassW(&wc)) {
        return 1;
    }

    HMENU hMenu = LoadMenuW(hInstance, MAKEINTRESOURCEW(IDR_MENU1));
    HWND hWnd = CreateWindowW(
        className,
        L"ЛР №4 (Вариант 4) — График y = x - sin(x) с использованием DLL",
        WS_OVERLAPPEDWINDOW,
        120, 80, 860, 600,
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

LRESULT CALLBACK MainWndProc(HWND hWnd, UINT msg, WPARAM wParam, LPARAM lParam) {
    static HMODULE   hDllGraphic      = NULL;
    static HMODULE   hDllDialog       = NULL;
    static pFnGraph  pfnGraph         = NULL;
    static pFnDialog pfnDialog        = NULL;
    static bool      dialogLoadFailed = false;

    switch (msg) {
        case WM_CREATE:
            g_Xmin = -10.0;
            g_Xmax =  10.0;

            // Явная загрузка первой DLL при создании главного окна
            hDllGraphic = LoadLibraryW(L"dll_graphic.dll");
            if (hDllGraphic == NULL) {
                MessageBoxW(hWnd,
                            L"Не удалось загрузить библиотеку dll_graphic.dll.\nПриложение будет закрыто.",
                            L"Критическая ошибка DLL", MB_ICONERROR | MB_OK);
                return -1; // Прекращает CreateWindow и завершает приложение
            }

            pfnGraph = Resolve<pFnGraph>(hDllGraphic, "Graph");
            if (pfnGraph == NULL) {
                MessageBoxW(hWnd,
                            L"Не удалось получить адрес функции Graph из dll_graphic.dll.\nПриложение будет закрыто.",
                            L"Критическая ошибка DLL", MB_ICONERROR | MB_OK);
                FreeLibrary(hDllGraphic);
                hDllGraphic = NULL;
                return -1;
            }
            return 0;

        case WM_COMMAND:
            if (LOWORD(wParam) == ID_INPUT) {
                OpenDialogViaDll(hWnd, hDllDialog, pfnDialog, dialogLoadFailed);
                return 0;
            }
            if (LOWORD(wParam) == ID_EXIT) {
                DestroyWindow(hWnd);
                return 0;
            }
            break;

        case WM_LBUTTONDOWN:
            OpenDialogViaDll(hWnd, hDllDialog, pfnDialog, dialogLoadFailed);
            return 0;

        case WM_PAINT: {
            PAINTSTRUCT ps;
            HDC dc = BeginPaint(hWnd, &ps);
            if (pfnGraph != NULL) {
                pfnGraph(hWnd, dc, g_Xmin, g_Xmax);
            }
            EndPaint(hWnd, &ps);
            return 0;
        }

        case WM_DESTROY:
            if (hDllGraphic) {
                FreeLibrary(hDllGraphic);
                hDllGraphic = NULL;
            }
            if (hDllDialog) {
                FreeLibrary(hDllDialog);
                hDllDialog = NULL;
            }
            PostQuitMessage(0);
            return 0;
    }

    return DefWindowProcW(hWnd, msg, wParam, lParam);
}
