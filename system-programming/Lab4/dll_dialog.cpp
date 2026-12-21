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

#if defined(_MSC_VER) && !defined(_WIN64)
#pragma comment(linker, "/export:ShowDialog=_ShowDialog@8")
#endif

static HINSTANCE g_hModule = NULL;
static double g_Min = -10.0;
static double g_Max =  10.0;

INT_PTR CALLBACK ParFun(HWND hDlg, UINT message, WPARAM wParam, LPARAM lParam);

BOOL WINAPI DllMain(HINSTANCE hInstDll, DWORD dwReason, LPVOID lpReserved) {
    (void)lpReserved;
    if (dwReason == DLL_PROCESS_ATTACH) {
        g_hModule = hInstDll;
    }
    return TRUE;
}

extern "C" __declspec(dllexport) void CALLBACK ShowDialog(double* xmin, double* xmax) {
    if (!xmin || !xmax) {
        return;
    }
    g_Min = *xmin;
    g_Max = *xmax;
    if (DialogBoxW(g_hModule, MAKEINTRESOURCEW(IDD_PARAMETERS), GetActiveWindow(), ParFun) == IDOK) {
        *xmin = g_Min;
        *xmax = g_Max;
    }
}

INT_PTR CALLBACK ParFun(HWND hDlg, UINT message, WPARAM wParam, LPARAM lParam) {
    (void)lParam;
    wchar_t bufMin[64], bufMax[64];

    switch (message) {
        case WM_INITDIALOG:
            swprintf(bufMin, 64, L"%.17g", g_Min);
            swprintf(bufMax, 64, L"%.17g", g_Max);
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
                    double d = newMin;
                    newMin = newMax;
                    newMax = d;
                }

                g_Min = newMin;
                g_Max = newMax;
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
