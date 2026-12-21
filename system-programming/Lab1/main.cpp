#ifndef UNICODE
#define UNICODE
#endif
#ifndef _UNICODE
#define _UNICODE
#endif

#include <windows.h>
#include <stdio.h>

// Глобальные дескрипторы главного и подчинённого окон
static HWND g_hMainWnd = NULL;
static HWND g_hSubWnd  = NULL;
static int  g_corner   = 0; // 0: левый верхний, 1: левый нижний, 2: правый нижний, 3: правый верхний

static const wchar_t CLASS_NAME[] = L"Lab1Var4WindowClass";

static const wchar_t* CORNER_NAMES[4] = {
    L"Левый верхний (0)",
    L"Левый нижний (1)",
    L"Правый нижний (2)",
    L"Правый верхний (3)"
};

// Прототипы функций
LRESULT CALLBACK WndProc(HWND hWnd, UINT msg, WPARAM wParam, LPARAM lParam);
BOOL RegWinClass(WNDPROC proc, LPCWSTR lpszClassName, HINSTANCE hInst);
void PositionSubWindow(int corner);

int WINAPI WinMain(HINSTANCE hInstance, HINSTANCE hPrevInstance, LPSTR lpCmdLine, int nCmdShow) {
    (void)hPrevInstance;
    (void)lpCmdLine;

    if (!RegWinClass(WndProc, CLASS_NAME, hInstance)) {
        MessageBoxW(NULL, L"Не удалось зарегистрировать оконный класс.", L"Ошибка", MB_ICONERROR | MB_OK);
        return 1;
    }

    // Создание главного окна
    const int mainW = 720;
    const int mainH = 480;
    const int mainX = 160;
    const int mainY = 120;

    g_hMainWnd = CreateWindowW(
        CLASS_NAME,
        L"ЛР №1 (Вариант 4) — Главное окно",
        WS_OVERLAPPEDWINDOW | WS_VISIBLE,
        mainX, mainY, mainW, mainH,
        NULL, NULL, hInstance, NULL
    );

    if (!g_hMainWnd) {
        MessageBoxW(NULL, L"Не удалось создать главное окно.", L"Ошибка", MB_ICONERROR | MB_OK);
        return 2;
    }

    // Создание подчинённого окна на основе того же класса
    RECT rcMain;
    GetWindowRect(g_hMainWnd, &rcMain);
    int subW = (rcMain.right - rcMain.left) / 2;
    int subH = (rcMain.bottom - rcMain.top) / 2;

    g_hSubWnd = CreateWindowW(
        CLASS_NAME,
        L"Подчинённое окно — Левый верхний (0)",
        WS_POPUP | WS_VISIBLE | WS_CAPTION | WS_THICKFRAME | WS_SYSMENU,
        rcMain.left, rcMain.top, subW, subH,
        g_hMainWnd, NULL, hInstance, NULL
    );

    if (!g_hSubWnd) {
        MessageBoxW(NULL, L"Не удалось создать подчинённое окно.", L"Ошибка", MB_ICONERROR | MB_OK);
        return 3;
    }

    ShowWindow(g_hMainWnd, nCmdShow);
    UpdateWindow(g_hMainWnd);
    ShowWindow(g_hSubWnd, SW_SHOW);
    UpdateWindow(g_hSubWnd);

    MSG msg;
    while (GetMessageW(&msg, NULL, 0, 0) > 0) {
        TranslateMessage(&msg);
        DispatchMessageW(&msg);
    }

    return (int)msg.wParam;
}

BOOL RegWinClass(WNDPROC proc, LPCWSTR lpszClassName, HINSTANCE hInst) {
    WNDCLASSW wc = {};
    wc.lpszClassName = lpszClassName;
    wc.hInstance     = hInst;
    wc.lpfnWndProc   = proc;
    wc.hCursor       = LoadCursorW(NULL, IDC_ARROW);
    wc.hIcon         = LoadIconW(NULL, IDI_APPLICATION);
    wc.lpszMenuName  = NULL;
    wc.hbrBackground = (HBRUSH)(COLOR_WINDOW + 1);
    wc.style         = CS_HREDRAW | CS_VREDRAW;
    wc.cbClsExtra    = 0;
    wc.cbWndExtra    = 0;
    return RegisterClassW(&wc) != 0;
}

void PositionSubWindow(int corner) {
    if (!IsWindow(g_hMainWnd) || !IsWindow(g_hSubWnd)) {
        return;
    }

    RECT rcMain, rcSub;
    GetWindowRect(g_hMainWnd, &rcMain);
    GetWindowRect(g_hSubWnd, &rcSub);

    int subW = rcSub.right - rcSub.left;
    int subH = rcSub.bottom - rcSub.top;
    int x = rcMain.left;
    int y = rcMain.top;

    // Обход углов главного окна против часовой стрелки:
    // 0: левый верхний -> 1: левый нижний -> 2: правый нижний -> 3: правый верхний
    switch (corner % 4) {
        case 0: // Левый верхний угол
            x = rcMain.left;
            y = rcMain.top;
            break;
        case 1: // Левый нижний угол
            x = rcMain.left;
            y = rcMain.bottom - subH;
            break;
        case 2: // Правый нижний угол
            x = rcMain.right - subW;
            y = rcMain.bottom - subH;
            break;
        case 3: // Правый верхний угол
            x = rcMain.right - subW;
            y = rcMain.top;
            break;
    }

    MoveWindow(g_hSubWnd, x, y, subW, subH, TRUE);

    wchar_t title[128];
    swprintf(title, 128, L"Подчинённое окно — %ls", CORNER_NAMES[corner % 4]);
    SetWindowTextW(g_hSubWnd, title);

    InvalidateRect(g_hMainWnd, NULL, TRUE);
    InvalidateRect(g_hSubWnd, NULL, TRUE);
}

LRESULT CALLBACK WndProc(HWND hWnd, UINT msg, WPARAM wParam, LPARAM lParam) {
    switch (msg) {
        case WM_LBUTTONDOWN:
            // Перемещение подчинённого окна в соседний угол против часовой стрелки
            if (IsWindow(g_hSubWnd)) {
                g_corner = (g_corner + 1) % 4;
                PositionSubWindow(g_corner);
            }
            return 0;

        case WM_MOVE:
        case WM_SIZE:
            if (hWnd == g_hMainWnd && IsWindow(g_hSubWnd)) {
                PositionSubWindow(g_corner);
            }
            return 0;

        case WM_PAINT: {
            PAINTSTRUCT ps;
            HDC hdc = BeginPaint(hWnd, &ps);
            RECT rc;
            GetClientRect(hWnd, &rc);

            SetBkMode(hdc, TRANSPARENT);
            wchar_t info[256];
            if (hWnd == g_hMainWnd) {
                swprintf(
                    info, 256,
                    L"Главное окно (ЛР №1, вариант 4)\n"
                    L"Щёлкните ЛКМ для перемещения подчинённого окна\n"
                    L"против часовой стрелки.\n"
                    L"Текущий угол: %ls",
                    CORNER_NAMES[g_corner]
                );
                RECT textRc = rc;
                textRc.left += 16;
                textRc.top  += 16;
                DrawTextW(hdc, info, -1, &textRc, DT_LEFT | DT_TOP | DT_WORDBREAK);
            } else {
                HBRUSH br = CreateSolidBrush(RGB(235, 243, 252));
                FillRect(hdc, &rc, br);
                DeleteObject(br);

                swprintf(
                    info, 256,
                    L"Подчинённое окно\n(тот же оконный класс)\n\n"
                    L"Позиция: %ls\n"
                    L"ЛКМ — следующий угол\nпротив часовой стрелки",
                    CORNER_NAMES[g_corner]
                );
                DrawTextW(hdc, info, -1, &rc, DT_CENTER | DT_VCENTER | DT_WORDBREAK);
            }

            EndPaint(hWnd, &ps);
            return 0;
        }

        case WM_DESTROY:
            if (hWnd == g_hMainWnd) {
                PostQuitMessage(0);
            } else if (hWnd == g_hSubWnd) {
                g_hSubWnd = NULL;
            }
            return 0;

        default:
            return DefWindowProcW(hWnd, msg, wParam, lParam);
    }
}
