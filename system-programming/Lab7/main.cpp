#ifndef UNICODE
#define UNICODE
#endif
#ifndef _UNICODE
#define _UNICODE
#endif

#include <windows.h>
#include <psapi.h>

static BOOL CALLBACK CountPages(LPVOID data, PENUM_PAGE_FILE_INFORMATION info, LPCWSTR) {
    if (info->TotalSize >= info->TotalInUse)
        *static_cast<ULONGLONG*>(data) += info->TotalSize - info->TotalInUse;
    return TRUE;
}
#include <commdlg.h>
#include <stdio.h>
#include <wchar.h>

#define IDC_COMBO_DRIVES    4001
#define IDC_EDIT_CLUSTERS   4002
#define IDC_BTN_CLUSTERS    4003
#define IDC_BTN_FILE_ID     4004
#define IDC_EDIT_MEM_INFO   4005
#define IDC_BTN_SAVE_MEM    4006

LRESULT CALLBACK SysInfoWndProc(HWND hWnd, UINT msg, WPARAM wParam, LPARAM lParam);

// Задание 1, п. 4: Общее количество кластеров на выбранном диске
static void QueryDriveClusters(HWND hCombo, HWND hEditClusters) {
    int idx = (int)SendMessageW(hCombo, CB_GETCURSEL, 0, 0);
    if (idx == CB_ERR) {
        SetWindowTextW(hEditClusters, L"Диск не выбран");
        return;
    }

    wchar_t drive[16] = {};
    SendMessageW(hCombo, CB_GETLBTEXT, (WPARAM)idx, (LPARAM)drive);

    DWORD sectorsPerCluster = 0;
    DWORD bytesPerSector    = 0;
    DWORD freeClusters      = 0;
    DWORD totalClusters     = 0;

    if (GetDiskFreeSpaceW(drive, &sectorsPerCluster, &bytesPerSector, &freeClusters, &totalClusters)) {
        // Для дисков большого объёма (> 2 ТБ) уточняем 64-битное число кластеров
        ULARGE_INTEGER availBytes = {}, totalBytes = {}, totalFreeBytes = {};
        unsigned long long clusterSize = (unsigned long long)sectorsPerCluster * bytesPerSector;
        unsigned long long exactTotalClusters = totalClusters;
        if (clusterSize > 0 && GetDiskFreeSpaceExW(drive, &availBytes, &totalBytes, &totalFreeBytes)) {
            exactTotalClusters = totalBytes.QuadPart / clusterSize;
        }

        wchar_t out[160];
        swprintf(out, 160, L"%llu кластеров (размер кластера: %llu байт)",
                 exactTotalClusters, clusterSize);
        SetWindowTextW(hEditClusters, out);
    } else {
        wchar_t out[128];
        swprintf(out, 128, L"Диск %ls недоступен (код ошибки: %lu)", drive, GetLastError());
        SetWindowTextW(hEditClusters, out);
    }
}

// Задание 1, п. 14: Идентификатор файла (диалог открытия файла + вывод в MessageBox)
static void QueryFileIdentifier(HWND hWnd) {
    wchar_t filePath[MAX_PATH] = L"";
    OPENFILENAMEW ofn = {};
    ofn.lStructSize = sizeof(ofn);
    ofn.hwndOwner   = hWnd;
    ofn.lpstrFilter = L"Все файлы (*.*)\0*.*\0Текстовые файлы (*.txt)\0*.txt\0";
    ofn.lpstrFile   = filePath;
    ofn.nMaxFile    = MAX_PATH;
    ofn.Flags       = OFN_FILEMUSTEXIST | OFN_PATHMUSTEXIST;
    ofn.lpstrTitle  = L"Выберите файл для получения идентификатора";

    if (!GetOpenFileNameW(&ofn)) {
        return;
    }

    HANDLE hFile = CreateFileW(
        filePath,
        0, // Запрос только метаданных (не требует прав чтения/записи)
        FILE_SHARE_READ | FILE_SHARE_WRITE | FILE_SHARE_DELETE,
        NULL,
        OPEN_EXISTING,
        FILE_ATTRIBUTE_NORMAL,
        NULL
    );

    if (hFile == INVALID_HANDLE_VALUE) {
        MessageBoxW(hWnd, L"Не удалось открыть выбранный файл.", L"Ошибка", MB_ICONERROR | MB_OK);
        return;
    }

    BY_HANDLE_FILE_INFORMATION fi = {};
    if (GetFileInformationByHandle(hFile, &fi)) {
        unsigned long long fileId =
            ((unsigned long long)fi.nFileIndexHigh << 32) | (unsigned long long)fi.nFileIndexLow;
        wchar_t msgBuf[512];
        swprintf(msgBuf, 512,
                 L"Файл: %ls\n\n"
                 L"Идентификатор файла (64-бит): 0x%016llX (%llu)\n"
                 L"nFileIndexHigh: 0x%08lX\n"
                 L"nFileIndexLow:  0x%08lX\n"
                 L"Серийный номер тома: 0x%08lX",
                 filePath, fileId, fileId,
                 fi.nFileIndexHigh, fi.nFileIndexLow, fi.dwVolumeSerialNumber);
        MessageBoxW(hWnd, msgBuf, L"Идентификатор файла (п. 14)", MB_ICONINFORMATION | MB_OK);
    } else {
        MessageBoxW(hWnd, L"Ошибка вызова GetFileInformationByHandle().", L"Ошибка", MB_ICONERROR | MB_OK);
    }

    CloseHandle(hFile);
}

// Задание 2, п. 4 и п. 10: Свободные байты в файле подкачки и общий размер ОЗУ
// Сохранение через CreateFile() (путь через GetSaveFileName) и просмотр в Notepad через CreateProcess()
static void SaveAndOpenMemoryInfo(HWND hWnd, HWND hEditMem) {
    MEMORYSTATUSEX ms = {};
    ms.dwLength = sizeof(ms);
    if (!GlobalMemoryStatusEx(&ms)) {
        MessageBoxW(hWnd, L"Ошибка получения параметров памяти (GlobalMemoryStatusEx).",
                    L"Ошибка", MB_ICONERROR | MB_OK);
        return;
    }

    SYSTEM_INFO systemInfo = {};
    GetSystemInfo(&systemInfo);
    ULONGLONG freePages = 0;
    ULONGLONG freeBytes = 0;
    if (EnumPageFilesW(CountPages, &freePages) && freePages > 0) {
        freeBytes = freePages * systemInfo.dwPageSize;
    } else {
        // Fallback на GlobalMemoryStatusEx() (если EnumPageFilesW недоступна, например в Wine/CrossOver)
        freeBytes = ms.ullAvailPageFile;
    }
    wchar_t reportW[1024];
    swprintf(reportW, 1024,
             L"Лабораторная работа №7 (Вариант 4) — Параметры виртуальной памяти\r\n"
             L"=================================================================\r\n"
             L"4. Количество свободных байтов в файле подкачки: %llu байт (%.2f ГиБ)\r\n"
             L"10. Общий размер оперативной памяти (ОЗУ):       %llu байт (%.2f ГиБ)\r\n",
             (unsigned long long)freeBytes,
             (double)freeBytes / (1024.0 * 1024.0 * 1024.0),
             (unsigned long long)ms.ullTotalPhys,
             (double)ms.ullTotalPhys / (1024.0 * 1024.0 * 1024.0));

    SetWindowTextW(hEditMem, reportW);

    wchar_t savePath[MAX_PATH] = L"memory_info_var4.txt";
    OPENFILENAMEW ofn = {};
    ofn.lStructSize = sizeof(ofn);
    ofn.hwndOwner   = hWnd;
    ofn.lpstrFilter = L"Текстовые файлы (*.txt)\0*.txt\0Все файлы (*.*)\0*.*\0";
    ofn.lpstrFile   = savePath;
    ofn.nMaxFile    = MAX_PATH;
    ofn.lpstrDefExt = L"txt";
    ofn.Flags       = OFN_OVERWRITEPROMPT | OFN_PATHMUSTEXIST;
    ofn.lpstrTitle  = L"Сохранить параметры виртуальной памяти";

    if (!GetSaveFileNameW(&ofn)) {
        return;
    }

    HANDLE hFile = CreateFileW(
        savePath,
        GENERIC_WRITE,
        0,
        NULL,
        CREATE_ALWAYS,
        FILE_ATTRIBUTE_NORMAL,
        NULL
    );

    if (hFile == INVALID_HANDLE_VALUE) {
        MessageBoxW(hWnd, L"Не удалось создать файл для сохранения параметров памяти.",
                    L"Ошибка", MB_ICONERROR | MB_OK);
        return;
    }

    // Конвертируем текст в UTF-8 с BOM для корректного отображения кириллицы в Блокноте
    const unsigned char bom[3] = { 0xEF, 0xBB, 0xBF };
    DWORD written = 0;
    char utf8Buf[4096];
    int len = WideCharToMultiByte(CP_UTF8, 0, reportW, -1, utf8Buf, sizeof utf8Buf, NULL, NULL);
    bool ok = len > 1 && WriteFile(hFile, bom, sizeof bom, &written, NULL)
        && written == sizeof bom
        && WriteFile(hFile, utf8Buf, (DWORD)(len - 1), &written, NULL)
        && written == (DWORD)(len - 1) && FlushFileBuffers(hFile);
    if (!CloseHandle(hFile) || !ok) {
        MessageBoxW(hWnd, L"Файл записан не полностью.", L"Ошибка сохранения", MB_ICONERROR);
        return;
    }

    // Открываем сохранённый файл в Блокноте с помощью CreateProcess()
    wchar_t cmdLine[MAX_PATH + 32];
    swprintf(cmdLine, MAX_PATH + 32, L"notepad.exe \"%ls\"", savePath);

    STARTUPINFOW si = {};
    si.cb = sizeof(si);
    PROCESS_INFORMATION pi = {};
    if (CreateProcessW(NULL, cmdLine, NULL, NULL, FALSE, 0, NULL, NULL, &si, &pi)) {
        CloseHandle(pi.hThread);
        CloseHandle(pi.hProcess);
    } else {
        MessageBoxW(hWnd, L"Файл сохранён, но не удалось запустить Блокнот (notepad.exe).",
                    L"Внимание", MB_ICONWARNING | MB_OK);
    }
}

int WINAPI WinMain(HINSTANCE hInstance, HINSTANCE hPrevInstance, LPSTR lpCmdLine, int nCmdShow) {
    (void)hPrevInstance;
    (void)lpCmdLine;

    const wchar_t className[] = L"Lab7Var4SysInfoClass";

    WNDCLASSW wc = {};
    wc.lpszClassName = className;
    wc.hInstance     = hInstance;
    wc.lpfnWndProc   = SysInfoWndProc;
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
        L"ЛР №7 (Вариант 4) — Параметры файловой системы и виртуальной памяти",
        WS_OVERLAPPED | WS_CAPTION | WS_SYSMENU | WS_MINIMIZEBOX,
        200, 140, 620, 410,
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

LRESULT CALLBACK SysInfoWndProc(HWND hWnd, UINT msg, WPARAM wParam, LPARAM lParam) {
    static HWND hComboDrives  = NULL;
    static HWND hEditClusters = NULL;
    static HWND hEditMem      = NULL;

    switch (msg) {
        case WM_CREATE: {
            HFONT hFont = (HFONT)GetStockObject(DEFAULT_GUI_FONT);

            HWND hControls[10];
            int c = 0;

            // Блок 1: Параметры файловой системы (п. 4 и п. 14)
            hControls[c++] = CreateWindowW(L"BUTTON", L"1. Параметры файловой системы (вариант 4: п. 4 и п. 14)",
                                           WS_CHILD | WS_VISIBLE | BS_GROUPBOX,
                                           14, 12, 578, 152, hWnd, NULL, NULL, NULL);

            hControls[c++] = CreateWindowW(L"STATIC", L"Выберите диск (GetLogicalDriveStrings):",
                                           WS_CHILD | WS_VISIBLE,
                                           28, 38, 250, 20, hWnd, NULL, NULL, NULL);

            hComboDrives = CreateWindowW(L"COMBOBOX", NULL,
                                         WS_CHILD | WS_VISIBLE | CBS_DROPDOWNLIST | WS_VSCROLL | WS_TABSTOP,
                                         290, 34, 110, 160, hWnd, (HMENU)IDC_COMBO_DRIVES, NULL, NULL);
            hControls[c++] = hComboDrives;

            hControls[c++] = CreateWindowW(L"BUTTON", L"Получить кластеры",
                                           WS_CHILD | WS_VISIBLE | WS_TABSTOP | BS_PUSHBUTTON,
                                           412, 33, 164, 26, hWnd, (HMENU)IDC_BTN_CLUSTERS, NULL, NULL);

            hControls[c++] = CreateWindowW(L"STATIC", L"Общее число кластеров (п. 4):",
                                           WS_CHILD | WS_VISIBLE,
                                           28, 76, 200, 20, hWnd, NULL, NULL, NULL);

            hEditClusters = CreateWindowW(L"EDIT", L"",
                                          WS_CHILD | WS_VISIBLE | WS_BORDER | ES_READONLY | ES_AUTOHSCROLL,
                                          232, 72, 344, 24, hWnd, (HMENU)IDC_EDIT_CLUSTERS, NULL, NULL);
            hControls[c++] = hEditClusters;

            hControls[c++] = CreateWindowW(L"BUTTON", L"Выбрать файл и показать идентификатор файла (п. 14, MessageBox)...",
                                           WS_CHILD | WS_VISIBLE | WS_TABSTOP | BS_PUSHBUTTON,
                                           28, 114, 548, 32, hWnd, (HMENU)IDC_BTN_FILE_ID, NULL, NULL);

            // Блок 2: Параметры виртуальной памяти (п. 4 и п. 10)
            hControls[c++] = CreateWindowW(L"BUTTON", L"2. Параметры виртуальной памяти (вариант 4: п. 4 и п. 10)",
                                           WS_CHILD | WS_VISIBLE | BS_GROUPBOX,
                                           14, 176, 578, 184, hWnd, NULL, NULL, NULL);

            hEditMem = CreateWindowW(L"EDIT", L"Нажмите кнопку ниже для расчёта, сохранения в файл и открытия в Блокноте.",
                                     WS_CHILD | WS_VISIBLE | WS_BORDER | ES_MULTILINE | ES_READONLY | WS_VSCROLL,
                                     28, 202, 548, 96, hWnd, (HMENU)IDC_EDIT_MEM_INFO, NULL, NULL);
            hControls[c++] = hEditMem;

            hControls[c++] = CreateWindowW(L"BUTTON", L"Получить параметры памяти, сохранить (CreateFile) и открыть в Notepad",
                                           WS_CHILD | WS_VISIBLE | WS_TABSTOP | BS_PUSHBUTTON,
                                           28, 312, 548, 34, hWnd, (HMENU)IDC_BTN_SAVE_MEM, NULL, NULL);

            for (int i = 0; i < c; ++i) {
                SendMessageW(hControls[i], WM_SETFONT, (WPARAM)hFont, TRUE);
            }

            // Заполняем список дисков функцией GetLogicalDriveStringsW()
            wchar_t drivesBuf[512] = {};
            DWORD len = GetLogicalDriveStringsW(511, drivesBuf);
            if (len > 0) {
                for (wchar_t* p = drivesBuf; *p != L'\0'; p += wcslen(p) + 1) {
                    SendMessageW(hComboDrives, CB_ADDSTRING, 0, (LPARAM)p);
                }
                SendMessageW(hComboDrives, CB_SETCURSEL, 0, 0);
                QueryDriveClusters(hComboDrives, hEditClusters);
            }
            return 0;
        }

        case WM_COMMAND: {
            WORD id   = LOWORD(wParam);
            WORD code = HIWORD(wParam);

            if (id == IDC_BTN_CLUSTERS || (id == IDC_COMBO_DRIVES && code == CBN_SELCHANGE)) {
                QueryDriveClusters(hComboDrives, hEditClusters);
                return 0;
            }
            if (id == IDC_BTN_FILE_ID) {
                QueryFileIdentifier(hWnd);
                return 0;
            }
            if (id == IDC_BTN_SAVE_MEM) {
                SaveAndOpenMemoryInfo(hWnd, hEditMem);
                return 0;
            }
            break;
        }

        case WM_DESTROY:
            PostQuitMessage(0);
            return 0;
    }

    return DefWindowProcW(hWnd, msg, wParam, lParam);
}
