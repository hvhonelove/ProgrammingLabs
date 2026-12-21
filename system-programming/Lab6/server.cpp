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
#include <stdio.h>
#include <stdlib.h>
#include "resource.h"

#define N 8

static HANDLE  g_hPipeWrite   = NULL;
static HWND    g_hwndNextView = NULL;
static int     g_matOrig[N][N]   = {0};
static int     g_matResult[N][N] = {0};
static bool    g_hasData         = false;
static HBITMAP g_hClipBmp        = NULL;
static BITMAP  g_clipBmpInfo     = {0};
static wchar_t g_status[256]     = L"Сервер ожидает матрицу по WM_COPYDATA и BMP из буфера обмена.";

LRESULT CALLBACK ServerWndProc(HWND hWnd, UINT msg, WPARAM wParam, LPARAM lParam);

// Вариант 4: В матрице B поменять местами строки, содержащие
// минимальный и максимальный положительные элементы (> 0).
static void TransformMatrixVar4(const int src[N][N], int dst[N][N], wchar_t* statusOut, size_t statusCap) {
    for (int i = 0; i < N; ++i) {
        for (int j = 0; j < N; ++j) {
            dst[i][j] = src[i][j];
        }
    }

    bool found = false;
    int minPos = 0, maxPos = 0;
    int minRow = -1, maxRow = -1;

    for (int i = 0; i < N; ++i) {
        for (int j = 0; j < N; ++j) {
            int val = dst[i][j];
            if (val > 0) {
                if (!found) {
                    found  = true;
                    minPos = maxPos = val;
                    minRow = maxRow = i;
                } else {
                    if (val < minPos) {
                        minPos = val;
                        minRow = i;
                    }
                    if (val > maxPos) {
                        maxPos = val;
                        maxRow = i;
                    }
                }
            }
        }
    }

    if (!found) {
        swprintf(statusOut, statusCap, L"Положительные элементы в матрице отсутствуют; матрица без изменений.");
        return;
    }

    if (minRow != maxRow) {
        for (int j = 0; j < N; ++j) {
            int tmp = dst[minRow][j];
            dst[minRow][j] = dst[maxRow][j];
            dst[maxRow][j] = tmp;
        }
        swprintf(statusOut, statusCap,
                 L"Поменяны строки %d (min полож. = %d) и %d (max полож. = %d). Ответ отправлен в канал.",
                 minRow + 1, minPos, maxRow + 1, maxPos);
    } else {
        swprintf(statusOut, statusCap,
                 L"Min полож. (%d) и max полож. (%d) находятся в одной строке %d.",
                 minPos, maxPos, minRow + 1);
    }
}

static void FetchBitmapFromClipboard(HWND hWnd) {
    if (!IsClipboardFormatAvailable(CF_BITMAP)) {
        return;
    }
    if (OpenClipboard(hWnd)) {
        // GetClipboardData(CF_BITMAP) инициирует WM_RENDERFORMAT в клиенте при отложенной передаче
        HBITMAP hClip = (HBITMAP)GetClipboardData(CF_BITMAP);
        if (hClip != NULL) {
            HBITMAP hCopy = (HBITMAP)CopyImage(hClip, IMAGE_BITMAP, 0, 0, 0);
            if (hCopy) {
                if (g_hClipBmp) {
                    DeleteObject(g_hClipBmp);
                }
                g_hClipBmp = hCopy;
                GetObjectW(g_hClipBmp, sizeof(BITMAP), &g_clipBmpInfo);
                swprintf(g_status, 256, L"Рисунок BMP получен из буфера обмена.");
            }
        }
        CloseClipboard();
        InvalidateRect(hWnd, NULL, TRUE);
    }
}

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

    // Получаем унаследованный дескриптор записи анонимного канала из командной строки
    if (lpCmdLine && lpCmdLine[0] != '\0') {
        unsigned long long handleVal = strtoull(lpCmdLine, NULL, 10);
        if (handleVal != 0) {
            g_hPipeWrite = (HANDLE)(UINT_PTR)handleVal;
        }
    }

    const wchar_t className[] = L"Lab6Var4ServerClass";

    WNDCLASSW wc = {0};
    wc.lpszClassName = className;
    wc.hInstance     = hInstance;
    wc.lpfnWndProc   = ServerWndProc;
    wc.hCursor       = LoadCursorW(NULL, IDC_ARROW);
    wc.hIcon         = LoadIconW(NULL, IDI_APPLICATION);
    wc.lpszMenuName  = NULL;
    wc.hbrBackground = (HBRUSH)(COLOR_WINDOW + 1);
    wc.style         = CS_HREDRAW | CS_VREDRAW;

    if (!RegisterClassW(&wc)) {
        return 1;
    }

    HMENU hMenu = LoadMenuW(hInstance, MAKEINTRESOURCEW(IDR_MENU_SERVER));
    HWND hWnd = CreateWindowW(
        className,
        L"ЛР №6 (Вариант 4) — Сервер",
        WS_OVERLAPPEDWINDOW,
        760, 80, 680, 470,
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

LRESULT CALLBACK ServerWndProc(HWND hWnd, UINT msg, WPARAM wParam, LPARAM lParam) {
    switch (msg) {
        case WM_CREATE:
            g_hwndNextView = SetClipboardViewer(hWnd);
            return 0;

        case WM_CHANGECBCHAIN:
            if ((HWND)wParam == g_hwndNextView) {
                g_hwndNextView = (HWND)lParam;
            } else if (g_hwndNextView != NULL) {
                SendMessageW(g_hwndNextView, msg, wParam, lParam);
            }
            return 0;

        case WM_DRAWCLIPBOARD:
            if (g_hwndNextView != NULL) {
                SendMessageW(g_hwndNextView, msg, wParam, lParam);
            }
            FetchBitmapFromClipboard(hWnd);
            return 0;

        case WM_COPYDATA: {
            const COPYDATASTRUCT* pCds = (const COPYDATASTRUCT*)lParam;
            if (!pCds || pCds->dwData != 1 || pCds->cbData != sizeof(g_matOrig) || !pCds->lpData) {
                return FALSE;
            }

            memcpy(g_matOrig, pCds->lpData, sizeof(g_matOrig));
            TransformMatrixVar4(g_matOrig, g_matResult, g_status, 256);
            g_hasData = true;

            // Обратная передача преобразованной матрицы клиенту через анонимный канал
            BOOL ok = FALSE;
            if (g_hPipeWrite != NULL) {
                DWORD written = 0;
                ok = WriteFile(g_hPipeWrite, g_matResult, sizeof(g_matResult), &written, NULL)
                     && (written == sizeof(g_matResult));
            }

            InvalidateRect(hWnd, NULL, TRUE);
            return ok ? TRUE : FALSE;
        }

        case WM_COMMAND:
            if (LOWORD(wParam) == ID_SRV_PASTE_BMP) {
                FetchBitmapFromClipboard(hWnd);
                return 0;
            }
            if (LOWORD(wParam) == ID_EXIT) {
                DestroyWindow(hWnd);
                return 0;
            }
            break;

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

            if (g_hasData) {
                DrawMatrix(hdc, L"Полученная матрица B (WM_COPYDATA):", g_matOrig, 16, 44);
                DrawMatrix(hdc, L"Результат B' (в анонимный канал):", g_matResult, 336, 44);
            }

            if (g_hClipBmp != NULL) {
                HDC hdcMem = CreateCompatibleDC(hdc);
                HBITMAP oldBmp = (HBITMAP)SelectObject(hdcMem, g_hClipBmp);
                SetTextColor(hdc, RGB(20, 40, 85));
                TextOutW(hdc, 16, 254, L"Рисунок BMP из буфера обмена:", 29);
                BitBlt(hdc, 16, 276, g_clipBmpInfo.bmWidth, g_clipBmpInfo.bmHeight, hdcMem, 0, 0, SRCCOPY);
                SelectObject(hdcMem, oldBmp);
                DeleteDC(hdcMem);
            }

            SelectObject(hdc, oldFont);
            DeleteObject(hFont);
            EndPaint(hWnd, &ps);
            return 0;
        }

        case WM_DESTROY:
            ChangeClipboardChain(hWnd, g_hwndNextView);
            if (g_hClipBmp)   { DeleteObject(g_hClipBmp);  g_hClipBmp   = NULL; }
            if (g_hPipeWrite) { CloseHandle(g_hPipeWrite); g_hPipeWrite = NULL; }
            PostQuitMessage(0);
            return 0;
    }

    return DefWindowProcW(hWnd, msg, wParam, lParam);
}
