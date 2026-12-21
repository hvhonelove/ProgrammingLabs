#include <cmath>
#include <cwctype>
#ifndef UNICODE
#define UNICODE
#endif
#ifndef _UNICODE
#define _UNICODE
#endif

#include <windows.h>
#include <stdio.h>
#include <stdlib.h>
#include <math.h>
#include "resource.h"

static HINSTANCE g_hInst = NULL;
static double g_Xmin = -10.0;
static double g_Xmax =  10.0;

// Вариант 4: y = x - sin(x)
static double fn(double x) {
    return x - sin(x);
}

LRESULT CALLBACK MainWndProc(HWND hWnd, UINT msg, WPARAM wParam, LPARAM lParam);
INT_PTR CALLBACK ParFun(HWND hDlg, UINT message, WPARAM wParam, LPARAM lParam);
void Graph(HWND hWnd, HDC dc, double xmin, double xmax);

int WINAPI WinMain(HINSTANCE hInstance, HINSTANCE hPrevInstance, LPSTR lpCmdLine, int nCmdShow) {
    (void)hPrevInstance;
    (void)lpCmdLine;

    g_hInst = hInstance;
    const wchar_t className[] = L"Lab3GraphWindow";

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
        L"ЛР №3 (Вариант 4) — График функции y = x - sin(x)",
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
    switch (msg) {
        case WM_CREATE:
            g_Xmin = -10.0;
            g_Xmax =  10.0;
            return 0;

        case WM_COMMAND:
            if (LOWORD(wParam) == ID_INPUT) {
                if (DialogBoxW(g_hInst, MAKEINTRESOURCEW(IDD_PARAMETERS), hWnd, ParFun) == IDOK) {
                    InvalidateRect(hWnd, NULL, TRUE);
                }
                return 0;
            }
            if (LOWORD(wParam) == ID_EXIT) {
                DestroyWindow(hWnd);
                return 0;
            }
            break;

        case WM_LBUTTONDOWN:
            if (DialogBoxW(g_hInst, MAKEINTRESOURCEW(IDD_PARAMETERS), hWnd, ParFun) == IDOK) {
                InvalidateRect(hWnd, NULL, TRUE);
            }
            return 0;

        case WM_PAINT: {
            PAINTSTRUCT ps;
            HDC dc = BeginPaint(hWnd, &ps);
            Graph(hWnd, dc, g_Xmin, g_Xmax);
            EndPaint(hWnd, &ps);
            return 0;
        }

        case WM_DESTROY:
            PostQuitMessage(0);
            return 0;
    }

    return DefWindowProcW(hWnd, msg, wParam, lParam);
}

INT_PTR CALLBACK ParFun(HWND hDlg, UINT message, WPARAM wParam, LPARAM lParam) {
    (void)lParam;
    wchar_t bufMin[64], bufMax[64];

    switch (message) {
        case WM_INITDIALOG:
            swprintf(bufMin, 64, L"%.17g", g_Xmin);
            swprintf(bufMax, 64, L"%.17g", g_Xmax);
            SetDlgItemTextW(hDlg, IDC_XMIN, bufMin);
            SetDlgItemTextW(hDlg, IDC_XMAX, bufMax);
            return TRUE;

        case WM_COMMAND:
            if (LOWORD(wParam) == IDOK) {
                GetDlgItemTextW(hDlg, IDC_XMIN, bufMin, 64);
                GetDlgItemTextW(hDlg, IDC_XMAX, bufMax, 64);

                auto parse = [](wchar_t* buf, double& value) {
                    for (wchar_t* p = buf; *p; ++p)
                        if (*p == L',') *p = L'.';
                    wchar_t* end;
                    value = wcstod(buf, &end);
                    if (end == buf || !std::isfinite(value)) return false;
                    while (iswspace(*end)) ++end;
                    return *end == 0;
                };
                double newMin, newMax;
                if (GetWindowTextLengthW(GetDlgItem(hDlg, IDC_XMIN)) >= 64 ||
                    GetWindowTextLengthW(GetDlgItem(hDlg, IDC_XMAX)) >= 64 ||
                    !parse(bufMin, newMin) || !parse(bufMax, newMax) ||
                    !std::isfinite(newMax - newMin) || newMin == newMax ||
                    newMin - sin(newMin) == newMax - sin(newMax)) {
                    MessageBoxW(hDlg, L"Введите различные конечные границы с различимыми значениями функции.",
                                L"Ошибка", MB_ICONERROR | MB_OK);
                    return TRUE;
                }
                if (newMin > newMax) {
                    double tmp = newMin;
                    newMin = newMax;
                    newMax = tmp;
                }

                g_Xmin = newMin;
                g_Xmax = newMax;
                EndDialog(hDlg, IDOK);
                return TRUE;
            }
            if (LOWORD(wParam) == IDCANCEL) {
                EndDialog(hDlg, IDCANCEL);
                return TRUE;
            }
            break;
    }
    return FALSE;
}

void Graph(HWND hWnd, HDC dc, double xmin, double xmax) {
    RECT rect;
    GetClientRect(hWnd, &rect);
    int W = rect.right - rect.left;
    int H = rect.bottom - rect.top;
    if (W < 20 || H < 20) {
        return;
    }

    const int n = 400;
    double hx = (xmax - xmin) / (double)n;
    // Производная 1 - cos(x) неотрицательна.
    double ymin = fn(xmin), ymax = fn(xmax);
    if (!(ymax > ymin)) return;
    --W;
    --H;

    HBRUSH bgBrush = CreateSolidBrush(RGB(245, 247, 250));
    FillRect(dc, &rect, bgBrush);
    DeleteObject(bgBrush);

    HFONT hFont = CreateFontW(15, 0, 0, 0, FW_NORMAL, FALSE, FALSE, FALSE,
                              DEFAULT_CHARSET, OUT_DEFAULT_PRECIS, CLIP_DEFAULT_PRECIS,
                              CLEARTYPE_QUALITY, DEFAULT_PITCH | FF_SWISS, L"Segoe UI");
    HFONT oldFont = (HFONT)SelectObject(dc, hFont);
    SetBkMode(dc, TRANSPARENT);
    SetTextColor(dc, RGB(30, 35, 45));

    // Координаты осей (x=0 -> x0, y=0 -> y0)
    auto axis = [](double a, double b, int extent) {
        if (a >= 0) return 0;
        if (b <= 0) return extent;
        return (int)lround(-a / (b - a) * extent);
    };
    int x0 = axis(xmin, xmax, W);
    int y0 = H - axis(ymin, ymax, H);

    HPEN gridPen = CreatePen(PS_DOT, 1, RGB(210, 216, 224));
    HPEN axisPen = CreatePen(PS_SOLID, 2, RGB(35, 42, 52));
    HPEN graphPen = CreatePen(PS_SOLID, 2, RGB(210, 42, 42));

    // Определение количества делений без наезда подписей
    SIZE sampleSz = {};
    GetTextExtentPoint32W(dc, L"-100.00", 7, &sampleSz);
    int minStepX = sampleSz.cx + 16;
    int minStepY = sampleSz.cy + 14;

    int delX = W / (minStepX > 1 ? minStepX : 60);
    if (delX < 2) delX = 2;
    if (delX > 12) delX = 12;

    int delY = H / (minStepY > 1 ? minStepY : 30);
    if (delY < 2) delY = 2;
    if (delY > 10) delY = 10;

    HPEN oldPen = (HPEN)SelectObject(dc, gridPen);
    for (int i = 1; i < delX; ++i) {
        int px = (int)((double)i * W / delX);
        MoveToEx(dc, px, 0, NULL);
        LineTo(dc, px, H);
    }
    for (int i = 1; i < delY; ++i) {
        int py = (int)((double)i * H / delY);
        MoveToEx(dc, 0, py, NULL);
        LineTo(dc, W, py);
    }

    // Оси OX и OY
    SelectObject(dc, axisPen);
    MoveToEx(dc, x0, 0, NULL);
    LineTo(dc, x0, H);
    MoveToEx(dc, 0, y0, NULL);
    LineTo(dc, W, y0);

    wchar_t label[32];
    RECT used[24];
    int count = 0;
    auto put = [&](int tx, int ty, SIZE sz) {
        RECT box = {tx, ty, tx + sz.cx, ty + sz.cy}, overlap;
        if (tx < 0 || ty < 0 || box.right > W || box.bottom > H) return;
        for (int j = 0; j < count; ++j)
            if (IntersectRect(&overlap, &box, &used[j])) return;
        InflateRect(&box, 4, 3);
        used[count++] = box;
        TextOutW(dc, tx, ty, label, (int)wcslen(label));
    };

    // Деления и подписи по оси OY
    double stepValY = (ymax - ymin) / delY;
    for (int i = 0; i <= delY; ++i) {
        int py = (int)((double)i * H / delY);
        MoveToEx(dc, x0 - 4, py, NULL);
        LineTo(dc, x0 + 5, py);

        double val = ymax - i * stepValY;
        swprintf(label, 32, L"%.8g", val);
        SIZE sz = {};
        GetTextExtentPoint32W(dc, label, (int)wcslen(label), &sz);

        int tx = (x0 + 8 + sz.cx < W) ? (x0 + 8) : (x0 - sz.cx - 8);
        int ty = py - sz.cy / 2;
        if (ty < 2) ty = 2;
        if (ty + sz.cy > H - 2) ty = H - sz.cy - 2;
        // Избегаем наложения на подпись оси OX вблизи y0
        if (abs(py - y0) < sz.cy + 4 && x0 > 10 && x0 < W - 10) {
            continue;
        }
        put(tx, ty, sz);
    }

    // Деления и подписи по оси OX
    double stepValX = (xmax - xmin) / delX;
    for (int i = 0; i <= delX; ++i) {
        int px = (int)((double)i * W / delX);
        MoveToEx(dc, px, y0 - 4, NULL);
        LineTo(dc, px, y0 + 5);

        double val = xmin + i * stepValX;
        swprintf(label, 32, L"%.8g", val);
        SIZE sz = {};
        GetTextExtentPoint32W(dc, label, (int)wcslen(label), &sz);

        int tx = px - sz.cx / 2;
        if (tx < 2) tx = 2;
        if (tx + sz.cx > W - 2) tx = W - sz.cx - 2;

        int ty = (y0 + 6 + sz.cy < H) ? (y0 + 6) : (y0 - sz.cy - 6);
        put(tx, ty, sz);
    }

    // Построение графика функции y = x - sin(x)
    SelectObject(dc, graphPen);
    for (int i = 0; i <= n; ++i) {
        double x = i == n ? xmax : xmin + i * hx;
        double y = fn(x);
        int px = (int)lround((double)i / n * W);
        int py = (int)((ymax - y) / (ymax - ymin) * H);
        if (i == 0) {
            MoveToEx(dc, px, py, NULL);
        } else {
            LineTo(dc, px, py);
        }
    }

    // Освобождение GDI-ресурсов (сначала возвращаем исходные объекты!)
    SelectObject(dc, oldPen);
    SelectObject(dc, oldFont);
    DeleteObject(gridPen);
    DeleteObject(axisPen);
    DeleteObject(graphPen);
    DeleteObject(hFont);
}
