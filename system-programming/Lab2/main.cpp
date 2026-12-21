#ifndef UNICODE
#define UNICODE
#endif
#ifndef _UNICODE
#define _UNICODE
#endif

#include <windows.h>
#include <stdio.h>
#include "printer.h"

#define IDC_BTN_PRINT      4001
#define IDC_BTN_LOAD_PAPER 4002
#define IDT_PRINT_TIMER    1

LRESULT CALLBACK PrinterWndProc(HWND hWnd, UINT msg, WPARAM wParam, LPARAM lParam);

static void UpdateControls(HWND hEdStatus, HWND hEdPaper, HWND hEdTime, HWND hEdCount,
                           HWND hBtnPrint, HWND hBtnLoad, const Printer& printer) {
    wchar_t buf[128];

    SetWindowTextW(hEdStatus, printer.isPrinting() ? L"Идёт печать" : L"Ожидание (простой)");
    SetWindowTextW(hEdPaper,  printer.isPaperLoaded() ? L"Заправлена (1 лист)" : L"Нет бумаги");

    if (printer.isPrinting()) {
        swprintf(buf, 128, L"Осталось: %d сек.", printer.getTimeLeft());
    } else {
        swprintf(buf, 128, L"Печать не выполняется");
    }
    SetWindowTextW(hEdTime, buf);

    swprintf(buf, 128, L"%d", printer.getPrintedPages());
    SetWindowTextW(hEdCount, buf);

    // Повторная заправка при наличии бумаги запрещена
    EnableWindow(hBtnLoad, printer.isPaperLoaded() ? FALSE : TRUE);
    // Кнопка «Печать» остаётся активной во время простоя; во время печати нажатие игнорируется моделью
    EnableWindow(hBtnPrint, TRUE);
}

int WINAPI WinMain(HINSTANCE hInstance, HINSTANCE hPrevInstance, LPSTR lpCmdLine, int nCmdShow) {
    (void)hPrevInstance;
    (void)lpCmdLine;

    const wchar_t className[] = L"Lab2PrinterClass";

    WNDCLASSW wc = {};
    wc.lpszClassName = className;
    wc.hInstance     = hInstance;
    wc.lpfnWndProc   = PrinterWndProc;
    wc.hCursor       = LoadCursorW(NULL, IDC_ARROW);
    wc.hIcon         = LoadIconW(NULL, IDI_APPLICATION);
    wc.lpszMenuName  = NULL;
    wc.hbrBackground = (HBRUSH)(COLOR_BTNFACE + 1);
    wc.style         = CS_HREDRAW | CS_VREDRAW;

    if (!RegisterClassW(&wc)) {
        return 1;
    }

    HWND hWnd = CreateWindowW(
        className,
        L"ЛР №2 (Вариант 4) — Имитационная модель: Принтер",
        WS_OVERLAPPED | WS_CAPTION | WS_SYSMENU | WS_MINIMIZEBOX,
        240, 180, 480, 290,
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

LRESULT CALLBACK PrinterWndProc(HWND hWnd, UINT msg, WPARAM wParam, LPARAM lParam) {
    static Printer printer;
    static HWND hEdStatus = NULL;
    static HWND hEdPaper  = NULL;
    static HWND hEdTime   = NULL;
    static HWND hEdCount  = NULL;
    static HWND hBtnPrint = NULL;
    static HWND hBtnLoad  = NULL;
    static HFONT hFont    = NULL;

    switch (msg) {
        case WM_CREATE: {
            hFont = (HFONT)GetStockObject(DEFAULT_GUI_FONT);

            HWND hLabels[4];
            hLabels[0] = CreateWindowW(L"STATIC", L"Состояние принтера:", WS_CHILD | WS_VISIBLE,
                                       16, 18, 175, 22, hWnd, NULL, NULL, NULL);
            hEdStatus  = CreateWindowW(L"EDIT", L"", WS_CHILD | WS_VISIBLE | WS_BORDER | ES_READONLY,
                                       200, 15, 250, 24, hWnd, NULL, NULL, NULL);

            hLabels[1] = CreateWindowW(L"STATIC", L"Бумага в лотке:", WS_CHILD | WS_VISIBLE,
                                       16, 52, 175, 22, hWnd, NULL, NULL, NULL);
            hEdPaper   = CreateWindowW(L"EDIT", L"", WS_CHILD | WS_VISIBLE | WS_BORDER | ES_READONLY,
                                       200, 49, 250, 24, hWnd, NULL, NULL, NULL);

            hLabels[2] = CreateWindowW(L"STATIC", L"Время до окончания:", WS_CHILD | WS_VISIBLE,
                                       16, 86, 175, 22, hWnd, NULL, NULL, NULL);
            hEdTime    = CreateWindowW(L"EDIT", L"", WS_CHILD | WS_VISIBLE | WS_BORDER | ES_READONLY,
                                       200, 83, 250, 24, hWnd, NULL, NULL, NULL);

            hLabels[3] = CreateWindowW(L"STATIC", L"Напечатано листов:", WS_CHILD | WS_VISIBLE,
                                       16, 120, 175, 22, hWnd, NULL, NULL, NULL);
            hEdCount   = CreateWindowW(L"EDIT", L"", WS_CHILD | WS_VISIBLE | WS_BORDER | ES_READONLY,
                                       200, 117, 250, 24, hWnd, NULL, NULL, NULL);

            hBtnLoad   = CreateWindowW(L"BUTTON", L"Заправка бумаги",
                                       WS_CHILD | WS_VISIBLE | WS_TABSTOP | BS_PUSHBUTTON,
                                       16, 162, 434, 34, hWnd, (HMENU)IDC_BTN_LOAD_PAPER, NULL, NULL);
            hBtnPrint  = CreateWindowW(L"BUTTON", L"Печать (1 мин)",
                                       WS_CHILD | WS_VISIBLE | WS_TABSTOP | BS_PUSHBUTTON,
                                       16, 206, 434, 34, hWnd, (HMENU)IDC_BTN_PRINT, NULL, NULL);

            for (int i = 0; i < 4; ++i) {
                SendMessageW(hLabels[i], WM_SETFONT, (WPARAM)hFont, TRUE);
            }
            SendMessageW(hEdStatus, WM_SETFONT, (WPARAM)hFont, TRUE);
            SendMessageW(hEdPaper,  WM_SETFONT, (WPARAM)hFont, TRUE);
            SendMessageW(hEdTime,   WM_SETFONT, (WPARAM)hFont, TRUE);
            SendMessageW(hEdCount,  WM_SETFONT, (WPARAM)hFont, TRUE);
            SendMessageW(hBtnLoad,  WM_SETFONT, (WPARAM)hFont, TRUE);
            SendMessageW(hBtnPrint, WM_SETFONT, (WPARAM)hFont, TRUE);

            UpdateControls(hEdStatus, hEdPaper, hEdTime, hEdCount, hBtnPrint, hBtnLoad, printer);
            return 0;
        }

        case WM_COMMAND: {
            WORD id = LOWORD(wParam);
            if (id == IDC_BTN_LOAD_PAPER) {
                LoadPaperResult res = printer.pressLoadPaper();
                if (res == LOAD_ALREADY_LOADED) {
                    MessageBoxW(hWnd, L"Бумага уже заправлена. Повторная заправка невозможна.",
                                L"Принтер", MB_ICONINFORMATION | MB_OK);
                }
                UpdateControls(hEdStatus, hEdPaper, hEdTime, hEdCount, hBtnPrint, hBtnLoad, printer);
            } else if (id == IDC_BTN_PRINT) {
                Printer previous = printer;
                PrintResult res = printer.pressPrint();
                if (res == PRINT_OK) {
                    // Таймер с интервалом 1000 мс (60 тиков = 1 минута)
                    if (!SetTimer(hWnd, IDT_PRINT_TIMER, 1000, NULL)) {
                        printer = previous;
                        MessageBoxW(hWnd, L"Не удалось запустить таймер.", L"Принтер", MB_ICONERROR);
                    }
                } else if (res == PRINT_NO_PAPER) {
                    MessageBoxW(hWnd, L"Невозможно начать печать: заправьте бумагу!",
                                L"Принтер", MB_ICONWARNING | MB_OK);
                }
                // Если PRINT_ALREADY_BUSY — во время печати нажатие на «Печать» не имеет эффекта
                UpdateControls(hEdStatus, hEdPaper, hEdTime, hEdCount, hBtnPrint, hBtnLoad, printer);
            }
            return 0;
        }

        case WM_TIMER:
            if (wParam == IDT_PRINT_TIMER) {
                bool finished = printer.tick();
                if (finished) {
                    KillTimer(hWnd, IDT_PRINT_TIMER);
                }
                UpdateControls(hEdStatus, hEdPaper, hEdTime, hEdCount, hBtnPrint, hBtnLoad, printer);
                if (finished) {
                    MessageBoxW(hWnd, L"Печать листа завершена!", L"Принтер", MB_ICONINFORMATION | MB_OK);
                }
            }
            return 0;

        case WM_DESTROY:
            KillTimer(hWnd, IDT_PRINT_TIMER);
            PostQuitMessage(0);
            return 0;

        default:
            return DefWindowProcW(hWnd, msg, wParam, lParam);
    }
}
