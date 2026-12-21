#ifndef UNICODE
#define UNICODE
#endif
#ifndef _UNICODE
#define _UNICODE
#endif

#include <windows.h>
#include <stdio.h>
#include <stdlib.h>

#define ID_EXIT 40005

// Имена именованных событий синхронизации (Вариант 4, Задание 2)
static wchar_t EVENT_PARENT_NAME[96], EVENT_CHILD_NAME[96];
static void EventNames(DWORD pid) {
    swprintf(EVENT_PARENT_NAME, 96, L"Local\\Lab5_Var4_ParentEvent_%lu", pid);
    swprintf(EVENT_CHILD_NAME, 96, L"Local\\Lab5_Var4_ChildEvent_%lu", pid);
}
static int frame = -1;
static const UINT NEXT_FRAME = WM_APP + 1;
static HANDLE parentProcess;
static const int SYNC_REPEATS = 6; // Количество повторов по варианту 4

static HANDLE        g_hEventParent = NULL;
static HANDLE        g_hEventChild  = NULL;
static HANDLE        g_hThread      = NULL;
static volatile LONG g_stopThread   = 0;

LRESULT CALLBACK ChildWndProc(HWND hWnd, UINT msg, WPARAM wParam, LPARAM lParam);
DWORD WINAPI ChildThreadFunc(LPVOID lpParam);

int WINAPI WinMain(HINSTANCE hInstance, HINSTANCE hPrevInstance, LPSTR lpCmdLine, int nCmdShow) {
    (void)hPrevInstance;
    DWORD pid = strtoul(lpCmdLine, NULL, 10);
    if (!pid || !(parentProcess = OpenProcess(SYNCHRONIZE, FALSE, pid))) return 1;
    EventNames(pid);

    const wchar_t className[] = L"Lab5Var4ChildClass";

    WNDCLASSW wc = {};
    wc.lpszClassName = className;
    wc.hInstance     = hInstance;
    wc.lpfnWndProc   = ChildWndProc;
    wc.hCursor       = LoadCursorW(NULL, IDC_ARROW);
    wc.hIcon         = LoadIconW(NULL, IDI_APPLICATION);
    wc.lpszMenuName  = NULL;
    wc.hbrBackground = (HBRUSH)(COLOR_WINDOW + 1);
    wc.style         = CS_HREDRAW | CS_VREDRAW;

    if (!RegisterClassW(&wc)) {
        return 1;
    }

    HWND hWnd = CreateWindowW(
        className,
        L"ЛР №5 (Вариант 4) — Дочерний процесс (RoundRect, 6 повторов)",
        WS_OVERLAPPEDWINDOW,
        730, 100, 620, 460,
        NULL, NULL, hInstance, NULL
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

// Вторичный поток дочернего процесса:
// перемещает прямоугольник с закруглёнными углами (RoundRect) по боковой диагонали
// сверху-вниз и обратно с интервалом 0,2 сек, по 6 повторов по очереди с родителем.
static void PaintFrame(HWND hWnd, HDC hdc) {
    if (frame < 0) return;
    int step = frame;
    const int totalSteps = 24;
    RECT rt;
    GetClientRect(hWnd, &rt);
    const int objW = 72;
    const int objH = 44;
        int minX = 12;
        int maxX = (rt.right - objW - 12 > minX) ? (rt.right - objW - 12) : minX;
        int minY = 12;
        int maxY = (rt.bottom - objH - 12 > minY) ? (rt.bottom - objH - 12) : minY;

        double t = (double)step / (double)totalSteps;
        int x = maxX - (int)(t * (maxX - minX));
        int y = minY + (int)(t * (maxY - minY));

        HPEN pen = CreatePen(PS_SOLID, 2, RGB(24, 128, 72));
        HBRUSH brush = CreateSolidBrush(RGB(205, 242, 218));
        HPEN oldPen = (HPEN)SelectObject(hdc, pen);
        HBRUSH oldBrush = (HBRUSH)SelectObject(hdc, brush);

        RoundRect(hdc, x, y, x + objW, y + objH, 16, 16);

        SelectObject(hdc, oldBrush);
        SelectObject(hdc, oldPen);
        DeleteObject(brush);
        DeleteObject(pen);
}
DWORD WINAPI ChildThreadFunc(LPVOID lpParam) {
    HWND hWnd = (HWND)lpParam;
    const int totalSteps = 24;

    int step = 0;
    int dir  = 1;

    while (!InterlockedCompareExchange(&g_stopThread, 0, 0)) {
        DWORD waitRes = WaitForSingleObject(g_hEventChild, 500);
        if (waitRes != WAIT_OBJECT_0) continue;
        if (InterlockedCompareExchange(&g_stopThread, 0, 0)) {
            break;
        }

        for (int k = 0; k < SYNC_REPEATS; ++k) {
            if (InterlockedCompareExchange(&g_stopThread, 0, 0)) {
                break;
            }

            PostMessageW(hWnd, NEXT_FRAME, step, 0);

            step += dir;
            if (step >= totalSteps) {
                step = totalSteps;
                dir = -1;
            } else if (step <= 0) {
                step = 0;
                dir = 1;
            }

            Sleep(200);
        }

        // Возвращаем управление родительскому процессу
        SetEvent(g_hEventParent);
    }

    return 0;
}

LRESULT CALLBACK ChildWndProc(HWND hWnd, UINT msg, WPARAM wParam, LPARAM lParam) {
    switch (msg) {
        case WM_CREATE: {
            HMENU hMenu = CreateMenu();
            HMENU hSub = CreatePopupMenu();
            AppendMenuW(hSub, MF_STRING, ID_EXIT, L"Выход");
            AppendMenuW(hMenu, MF_POPUP, (UINT_PTR)hSub, L"Потоки");
            SetMenu(hWnd, hMenu);

            // Открываем именованные события, созданные родительским процессом
            g_hEventParent = OpenEventW(EVENT_ALL_ACCESS, FALSE, EVENT_PARENT_NAME);
            g_hEventChild  = OpenEventW(EVENT_ALL_ACCESS, FALSE, EVENT_CHILD_NAME);

            if (!g_hEventParent || !g_hEventChild) {
                MessageBoxW(hWnd,
                            L"Не удалось открыть именованные события синхронизации.\nЗапустите дочерний процесс из родительского приложения.",
                            L"Ошибка синхронизации", MB_ICONERROR | MB_OK);
                return -1;
            }

            if (!SetTimer(hWnd, 1, 100, NULL)) return -1;
            g_hThread = CreateThread(NULL, 0, ChildThreadFunc, hWnd, 0, NULL);
            return g_hThread ? 0 : -1;
        }

        case WM_COMMAND:
            if (LOWORD(wParam) == ID_EXIT) {
                DestroyWindow(hWnd);
                return 0;
            }
            break;

        case WM_TIMER:
            if (WaitForSingleObject(parentProcess, 0) == WAIT_OBJECT_0)
                DestroyWindow(hWnd);
            return 0;
        case NEXT_FRAME:
            frame = (int)wParam;
            InvalidateRect(hWnd, NULL, TRUE);
            UpdateWindow(hWnd);
            return 0;
        case WM_PAINT: {
            PAINTSTRUCT ps;
            HDC hdc = BeginPaint(hWnd, &ps);

            PaintFrame(hWnd, hdc);
            EndPaint(hWnd, &ps);
            return 0;
        }

        case WM_DESTROY:
            InterlockedExchange(&g_stopThread, 1);
            if (g_hEventChild)  SetEvent(g_hEventChild);
            KillTimer(hWnd, 1);
            CloseHandle(parentProcess);
            if (g_hThread) {
                WaitForSingleObject(g_hThread, INFINITE);
                CloseHandle(g_hThread);
                g_hThread = NULL;
            }
            if (g_hEventParent) { CloseHandle(g_hEventParent); g_hEventParent = NULL; }
            if (g_hEventChild)  { CloseHandle(g_hEventChild);  g_hEventChild  = NULL; }
            PostQuitMessage(0);
            return 0;
    }

    return DefWindowProcW(hWnd, msg, wParam, lParam);
}
