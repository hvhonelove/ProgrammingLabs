#ifndef PRINTER_H
#define PRINTER_H

enum PrintResult {
    PRINT_OK = 0,
    PRINT_NO_PAPER = 1,
    PRINT_ALREADY_BUSY = 2
};

enum LoadPaperResult {
    LOAD_OK = 0,
    LOAD_ALREADY_LOADED = 1
};

class Printer {
private:
    bool printing;       // true — выполняется печать
    bool paperLoaded;    // true — в лотке заправлен лист бумаги
    int  timeLeft;       // оставшееся время печати (в секундах, 60 сек = 1 мин)
    int  printedPages;   // количество напечатанных страниц

public:
    static const int PRINT_DURATION_SEC = 60;

    Printer();

    // Нажатие кнопки «Печать»
    PrintResult pressPrint();

    // Нажатие кнопки «Заправка бумаги»
    LoadPaperResult pressLoadPaper();

    // Тик таймера (1 секунда); возвращает true, если печать завершилась на этом тике
    bool tick();

    // Геттеры состояния модели
    bool isPrinting() const;
    bool isPaperLoaded() const;
    int  getTimeLeft() const;
    int  getPrintedPages() const;
};

#endif // PRINTER_H
