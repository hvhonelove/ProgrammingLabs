#ifndef UNICODE
#define UNICODE
#endif
#ifndef _UNICODE
#define _UNICODE
#endif

#include <windows.h>
#include <stdio.h>
#include <math.h>

#if defined(_MSC_VER) && !defined(_WIN64)
#pragma comment(linker, "/export:Graph=_Graph@24")
#endif

// Вариант 4: y = x - sin(x)
static double fn(double x) {
    return x - sin(x);
}

BOOL WINAPI DllMain(HINSTANCE hInstDll, DWORD dwReason, LPVOID lpReserved) {
    (void)hInstDll;
    (void)dwReason;
    (void)lpReserved;
    return TRUE;
}

extern "C" __declspec(dllexport) void CALLBACK Graph(HWND hWnd, HDC dc, double xmin, double xmax) {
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

    auto axis = [](double a, double b, int extent) {
        if (a >= 0) return 0;
        if (b <= 0) return extent;
        return (int)lround(-a / (b - a) * extent);
    };
    int x0 = axis(xmin, xmax, W);
    int y0 = H - axis(ymin, ymax, H);

    HPEN gridPen  = CreatePen(PS_DOT, 1, RGB(210, 216, 224));
    HPEN axisPen  = CreatePen(PS_SOLID, 2, RGB(35, 42, 52));
    HPEN graphPen = CreatePen(PS_SOLID, 2, RGB(210, 42, 42));

    SIZE sampleSz = {};
    GetTextExtentPoint32W(dc, L"-100.00", 7, &sampleSz);
    int delX = W / (sampleSz.cx + 16);
    if (delX < 2) delX = 2;
    if (delX > 12) delX = 12;

    int delY = H / (sampleSz.cy + 14);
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
    double stepValY = (ymax - ymin) / delY;
    for (int i = 0; i <= delY; ++i) {
        int py = (int)((double)i * H / delY);
        MoveToEx(dc, x0 - 4, py, NULL);
        LineTo(dc, x0 + 5, py);

        swprintf(label, 32, L"%.8g", ymax - i * stepValY);
        SIZE sz = {};
        GetTextExtentPoint32W(dc, label, (int)wcslen(label), &sz);

        int tx = (x0 + 8 + sz.cx < W) ? (x0 + 8) : (x0 - sz.cx - 8);
        int ty = py - sz.cy / 2;
        if (ty < 2) ty = 2;
        if (ty + sz.cy > H - 2) ty = H - sz.cy - 2;
        if (abs(py - y0) < sz.cy + 4 && x0 > 10 && x0 < W - 10) {
            continue;
        }
        put(tx, ty, sz);
    }

    double stepValX = (xmax - xmin) / delX;
    for (int i = 0; i <= delX; ++i) {
        int px = (int)((double)i * W / delX);
        MoveToEx(dc, px, y0 - 4, NULL);
        LineTo(dc, px, y0 + 5);

        swprintf(label, 32, L"%.8g", xmin + i * stepValX);
        SIZE sz = {};
        GetTextExtentPoint32W(dc, label, (int)wcslen(label), &sz);

        int tx = px - sz.cx / 2;
        if (tx < 2) tx = 2;
        if (tx + sz.cx > W - 2) tx = W - sz.cx - 2;

        int ty = (y0 + 6 + sz.cy < H) ? (y0 + 6) : (y0 - sz.cy - 6);
        put(tx, ty, sz);
    }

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

    SelectObject(dc, oldPen);
    SelectObject(dc, oldFont);
    DeleteObject(gridPen);
    DeleteObject(axisPen);
    DeleteObject(graphPen);
    DeleteObject(hFont);
}
