#ifndef UNICODE
#define UNICODE
#endif
#ifndef _UNICODE
#define _UNICODE
#endif

#include <windows.h>
#include <stdio.h>
#include <wchar.h>

#define ID_THREAD1_RESUME  40001
#define ID_THREAD1_SUSPEND 40002
#define ID_THREAD2_START   40003
#define ID_START_CHILD     40004
#define ID_EXIT            40005

// Имена именованных событий синхронизации (Вариант 4, Задание 2)
static wchar_t EVENT_PARENT_NAME[96], EVENT_CHILD_NAME[96];
static void EventNames(DWORD pid) {
    swprintf(EVENT_PARENT_NAME, 96, L"Local\\Lab5_Var4_ParentEvent_%lu", pid);
    swprintf(EVENT_CHILD_NAME, 96, L"Local\\Lab5_Var4_ChildEvent_%lu", pid);
}
static int frame = -1;
static const UINT NEXT_FRAME = WM_APP + 1;
static const int SYNC_REPEATS = 6; // Количество повторов по варианту 4

// Параметры для второго вторичного потока (параллелограмм со сторонами || OY)
struct ParallelogramParams {
    HWND  hWnd;
    POINT topLeft;   // координаты левого верхнего угла
    POINT topRight;  // координаты правого верхнего угла
    int   sideLenY;  // длина стороны, параллельной оси Y
};

static HANDLE        g_hEventParent  = NULL;
static HANDLE        g_hEventChild   = NULL;
static HANDLE        g_hThread1      = NULL;
static volatile LONG g_stopThreads   = 0;
static volatile LONG session = 0;
static LONG generation = 0;
static HANDLE runGate;
static SRWLOCK sessionLock = SRWLOCK_INIT;
static POINT shape[4];
static bool hasShape = false;
static bool          g_thread1Active = false;

LRESULT CALLBACK ParentWndProc(HWND hWnd, UINT msg, WPARAM wParam, LPARAM lParam);
DWORD WINAPI ThreadFunc1(LPVOID lpParam);
DWORD WINAPI ThreadFunc2(LPVOID lpParam);

int WINAPI WinMain(HINSTANCE hInstance, HINSTANCE hPrevInstance, LPSTR lpCmdLine, int nCmdShow) {
    (void)hPrevInstance;
    (void)lpCmdLine;

    const wchar_t className[] = L"Lab5Var4ParentClass";

    WNDCLASSW wc = {};
    wc.lpszClassName = className;
    wc.hInstance     = hInstance;
    wc.lpfnWndProc   = ParentWndProc;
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
        L"ЛР №5 (Вариант 4) — Родительский процесс (строка + параллелограмм)",
        WS_OVERLAPPEDWINDOW,
        80, 100, 620, 460,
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

// Первый вторичный поток: перемещает строку по боковой диагонали
// сверху-вниз (правый верхний -> левый нижний угол) и обратно с интервалом 0,2 сек.
// В режиме синхронизации выполняет по 6 шагов поочерёдно с дочерним процессом.
static void PaintFrame(HWND hWnd, HDC hdc) {
    if (frame < 0) return;
    int step = frame;
    const wchar_t text[] = L"ЛР №5 (Вар. 4)";
    const int textLen = (int)wcslen(text);
    const int totalSteps = 24;
    RECT rt;
    GetClientRect(hWnd, &rt);
        HFONT hFont = CreateFontW(20, 0, 0, 0, FW_SEMIBOLD, FALSE, FALSE, FALSE,
                                  DEFAULT_CHARSET, OUT_DEFAULT_PRECIS, CLIP_DEFAULT_PRECIS,
                                  CLEARTYPE_QUALITY, DEFAULT_PITCH | FF_SWISS, L"Segoe UI");
        HFONT oldFont = (HFONT)SelectObject(hdc, hFont);

        SIZE sz = {};
        GetTextExtentPoint32W(hdc, text, textLen, &sz);
        int minX = 10;
        int maxX = (rt.right - sz.cx - 10 > minX) ? (rt.right - sz.cx - 10) : minX;
        int minY = 10;
        int maxY = (rt.bottom - sz.cy - 10 > minY) ? (rt.bottom - sz.cy - 10) : minY;

        double t = (double)step / (double)totalSteps;
        int x = maxX - (int)(t * (maxX - minX));
        int y = minY + (int)(t * (maxY - minY));

        SetBkMode(hdc, OPAQUE);
        SetBkColor(hdc, GetSysColor(COLOR_WINDOW));
        SetTextColor(hdc, RGB(20, 75, 165));
        TextOutW(hdc, x, y, text, textLen);
        SelectObject(hdc, oldFont);
        DeleteObject(hFont);
}

DWORD WINAPI ThreadFunc1(LPVOID lpParam) {
    HWND hWnd = (HWND)lpParam;
    int step = 0, dir = 1, left = 0;
    LONG previous = 0;
    while (!InterlockedCompareExchange(&g_stopThreads, 0, 0)) {
        if (WaitForSingleObject(runGate, 50) != WAIT_OBJECT_0) continue;
        AcquireSRWLockExclusive(&sessionLock);
        LONG current = session;
        if (previous != current) {
            previous = current;
            left = 0;
        }
        if (current && !left) {
            if (WaitForSingleObject(g_hEventParent, 0) != WAIT_OBJECT_0) {
                ReleaseSRWLockExclusive(&sessionLock);
                Sleep(10);
                continue;
            }
            left = SYNC_REPEATS;
        }
        ReleaseSRWLockExclusive(&sessionLock);
        PostMessageW(hWnd, NEXT_FRAME, step, 0);
        step += dir;
        if (step == 24 || step == 0) dir = -dir;
        Sleep(200);
        AcquireSRWLockExclusive(&sessionLock);
        if (current && current == session && --left == 0)
            SetEvent(g_hEventChild);
        ReleaseSRWLockExclusive(&sessionLock);
    }
    return 0;
}

// Второй вторичный поток: рисует параллелограмм, две стороны которого параллельны оси Y
DWORD WINAPI ThreadFunc2(LPVOID lpParam) {
    ParallelogramParams* params = (ParallelogramParams*)lpParam;
    if (!params) {
        return 1;
    }

    POINT pts[4];
    pts[0] = params->topLeft;                                           // левый верхний угол
    pts[1] = params->topRight;                                          // правый верхний угол
    pts[2].x = params->topRight.x;
    pts[2].y = params->topRight.y + params->sideLenY;                   // правый нижний (сторона || OY)
    pts[3].x = params->topLeft.x;
    pts[3].y = params->topLeft.y + params->sideLenY;                    // левый нижний  (сторона || OY)

    // Передаём вершины главному потоку для перерисовки.
    AcquireSRWLockExclusive(&sessionLock);
    for (int i = 0; i < 4; ++i) shape[i] = pts[i];
    hasShape = true;
    ReleaseSRWLockExclusive(&sessionLock);
    PostMessageW(params->hWnd, WM_APP + 2, 0, 0);
    delete params;
    return 0;
}

static void DrawShape(HDC hdc, POINT* pts) {
        HPEN pen = CreatePen(PS_SOLID, 2, RGB(180, 40, 40));
        HBRUSH brush = CreateSolidBrush(RGB(255, 232, 224));
        HPEN oldPen = (HPEN)SelectObject(hdc, pen);
        HBRUSH oldBrush = (HBRUSH)SelectObject(hdc, brush);

        Polygon(hdc, pts, 4);

        SelectObject(hdc, oldBrush);
        SelectObject(hdc, oldPen);
        DeleteObject(brush);
        DeleteObject(pen);
}

LRESULT CALLBACK ParentWndProc(HWND hWnd, UINT msg, WPARAM wParam, LPARAM lParam) {
    static HMENU hMenu = NULL;
    static HMENU hSubMenu = NULL;
    static PROCESS_INFORMATION pi = {};
    static bool childLaunched = false, started = false;

    switch (msg) {
        case WM_CREATE: {
            hMenu = CreateMenu();
            hSubMenu = CreatePopupMenu();
            AppendMenuW(hSubMenu, MF_STRING, ID_THREAD1_RESUME,  L"Возобновить поток 1");
            AppendMenuW(hSubMenu, MF_STRING | MF_GRAYED, ID_THREAD1_SUSPEND, L"Приостановить поток 1");
            AppendMenuW(hSubMenu, MF_SEPARATOR, 0, NULL);
            AppendMenuW(hSubMenu, MF_STRING, ID_THREAD2_START,   L"Запустить поток 2 (Параллелограмм)");
            AppendMenuW(hSubMenu, MF_SEPARATOR, 0, NULL);
            AppendMenuW(hSubMenu, MF_STRING, ID_START_CHILD,     L"Запустить дочерний процесс (синхронизация)");
            AppendMenuW(hSubMenu, MF_SEPARATOR, 0, NULL);
            AppendMenuW(hSubMenu, MF_STRING, ID_EXIT,            L"Выход");
            AppendMenuW(hMenu, MF_POPUP, (UINT_PTR)hSubMenu, L"Потоки");
            SetMenu(hWnd, hMenu);

            // Создаём два именованных события с автосбросом
            EventNames(GetCurrentProcessId());
            runGate = CreateEventW(NULL, TRUE, FALSE, NULL);
            g_hEventParent = CreateEventW(NULL, FALSE, TRUE,  EVENT_PARENT_NAME);
            g_hEventChild  = CreateEventW(NULL, FALSE, FALSE, EVENT_CHILD_NAME);

            // Первый вторичный поток создаётся в приостановленном состоянии
            if (!runGate || !g_hEventParent || !g_hEventChild ||
                !SetTimer(hWnd, 1, 100, NULL)) return -1;
            g_hThread1 = CreateThread(NULL, 0, ThreadFunc1, hWnd, CREATE_SUSPENDED, NULL);
            if (!g_hThread1) return -1;

            g_thread1Active = false;
            return 0;
        }

        case WM_COMMAND: {
            switch (LOWORD(wParam)) {
                case ID_THREAD1_RESUME:
                    if (g_hThread1 && !g_thread1Active) {
                        if (!started) { ResumeThread(g_hThread1); started = true; }
                        SetEvent(runGate);
                        g_thread1Active = true;
                        EnableMenuItem(hSubMenu, ID_THREAD1_RESUME,  MF_BYCOMMAND | MF_GRAYED);
                        EnableMenuItem(hSubMenu, ID_THREAD1_SUSPEND, MF_BYCOMMAND | MF_ENABLED);
                    }
                    break;

                case ID_THREAD1_SUSPEND:
                    if (g_hThread1 && g_thread1Active) {
                        ResetEvent(runGate);
                        g_thread1Active = false;
                        EnableMenuItem(hSubMenu, ID_THREAD1_RESUME,  MF_BYCOMMAND | MF_ENABLED);
                        EnableMenuItem(hSubMenu, ID_THREAD1_SUSPEND, MF_BYCOMMAND | MF_GRAYED);
                    }
                    break;

                case ID_THREAD2_START: {
                    ParallelogramParams* params = new ParallelogramParams;
                    params->hWnd     = hWnd;
                    params->topLeft  = { 110, 95 };
                    params->topRight = { 330, 155 };
                    params->sideLenY = 140; // две стороны параллельны оси Y
                    HANDLE hThread2 = CreateThread(NULL, 0, ThreadFunc2, params, 0, NULL);
                    if (hThread2) {
                        CloseHandle(hThread2);
                    } else {
                        delete params;
                    }
                    break;
                }

                case ID_START_CHILD: {
                    if (childLaunched) {
                        break;
                    }
                    wchar_t exePath[MAX_PATH] = {};
                    GetModuleFileNameW(NULL, exePath, MAX_PATH);
                    wchar_t* slash = wcsrchr(exePath, L'\\');
                    if (slash) {
                        wcscpy(slash + 1, L"Lab5_Child.exe");
                    } else {
                        wcscpy(exePath, L"Lab5_Child.exe");
                    }

                    STARTUPINFOW si = {};
                    si.cb = sizeof(si);
                    ZeroMemory(&pi, sizeof(pi));

                    wchar_t args[MAX_PATH + 32];
                    swprintf(args, MAX_PATH + 32, L"\"%ls\" %lu", exePath, GetCurrentProcessId());

                    if (CreateProcessW(NULL, args, NULL, NULL, FALSE, 0, NULL, NULL, &si, &pi)) {
                        childLaunched = true;
                        AcquireSRWLockExclusive(&sessionLock);
                        ResetEvent(g_hEventChild);
                        SetEvent(g_hEventParent);
                        session = ++generation;
                        ReleaseSRWLockExclusive(&sessionLock);
                        EnableMenuItem(hSubMenu, ID_START_CHILD, MF_BYCOMMAND | MF_GRAYED);
                        if (g_hThread1 && !g_thread1Active) {
                            if (!started) { ResumeThread(g_hThread1); started = true; }
                            SetEvent(runGate);
                            g_thread1Active = true;
                            EnableMenuItem(hSubMenu, ID_THREAD1_RESUME,  MF_BYCOMMAND | MF_GRAYED);
                            EnableMenuItem(hSubMenu, ID_THREAD1_SUSPEND, MF_BYCOMMAND | MF_ENABLED);
                        }
                    } else {

                        MessageBoxW(hWnd,
                                    L"Не удалось запустить Lab5_Child.exe.\nУбедитесь, что файл находится в одной папке с Lab5_Parent.exe.",
                                    L"Ошибка запуска", MB_ICONERROR | MB_OK);
                    }
                    break;
                }

                case ID_EXIT:
                    DestroyWindow(hWnd);
                    break;
            }
            return 0;
        }

        case WM_TIMER:
            if (childLaunched && WaitForSingleObject(pi.hProcess, 0) == WAIT_OBJECT_0) {
                AcquireSRWLockExclusive(&sessionLock);
                session = 0;
                ReleaseSRWLockExclusive(&sessionLock);
                CloseHandle(pi.hThread);
                CloseHandle(pi.hProcess);
                childLaunched = false;
                EnableMenuItem(hSubMenu, ID_START_CHILD, MF_BYCOMMAND | MF_ENABLED);
            }
            return 0;
        case WM_APP + 2:
            InvalidateRect(hWnd, NULL, TRUE);
            return 0;
        case NEXT_FRAME:
            frame = (int)wParam;
            InvalidateRect(hWnd, NULL, TRUE);
            UpdateWindow(hWnd);
            return 0;
        case WM_PAINT: {
            PAINTSTRUCT ps;
            HDC hdc = BeginPaint(hWnd, &ps);
            AcquireSRWLockShared(&sessionLock);
            if (hasShape) DrawShape(hdc, shape);
            ReleaseSRWLockShared(&sessionLock);
            PaintFrame(hWnd, hdc);
            EndPaint(hWnd, &ps);
            return 0;
        }

        case WM_DESTROY:
            InterlockedExchange(&g_stopThreads, 1);
            if (g_hEventParent) SetEvent(g_hEventParent);
            if (g_hEventChild)  SetEvent(g_hEventChild);
            if (g_hThread1) {
                KillTimer(hWnd, 1);
                if (!started) ResumeThread(g_hThread1);
                SetEvent(runGate);
                WaitForSingleObject(g_hThread1, INFINITE);
                CloseHandle(runGate);
                CloseHandle(g_hThread1);
                g_hThread1 = NULL;
            }
            if (childLaunched) {
                CloseHandle(pi.hThread);
                CloseHandle(pi.hProcess);
                childLaunched = false;
            }
            if (g_hEventParent) { CloseHandle(g_hEventParent); g_hEventParent = NULL; }
            if (g_hEventChild)  { CloseHandle(g_hEventChild);  g_hEventChild  = NULL; }
            PostQuitMessage(0);
            return 0;
    }

    return DefWindowProcW(hWnd, msg, wParam, lParam);
}
