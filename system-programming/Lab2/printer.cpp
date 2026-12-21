#include "printer.h"

// Начальная конфигурация: принтер без бумаги, печать не выполняется
Printer::Printer()
    : printing(false),
      paperLoaded(false),
      timeLeft(0),
      printedPages(0) {}

PrintResult Printer::pressPrint() {
    // Во время печати нажатие на кнопку «Печать» ничего не производит
    if (printing) {
        return PRINT_ALREADY_BUSY;
    }
    // Печать без заправленной бумаги производиться не может
    if (!paperLoaded) {
        return PRINT_NO_PAPER;
    }

    // Лист подаётся в механизм печати; лоток освобождается,
    // поэтому во время печати можно заправить ещё один лист
    paperLoaded = false;
    printing    = true;
    timeLeft    = PRINT_DURATION_SEC;
    return PRINT_OK;
}

LoadPaperResult Printer::pressLoadPaper() {
    // Если бумага уже заправлена, повторно заправляться не может
    if (paperLoaded) {
        return LOAD_ALREADY_LOADED;
    }

    paperLoaded = true;
    return LOAD_OK;
}

bool Printer::tick() {
    if (!printing) {
        return false;
    }

    if (timeLeft > 0) {
        --timeLeft;
    }

    if (timeLeft <= 0) {
        printing = false;
        timeLeft = 0;
        ++printedPages;
        return true;
    }

    return false;
}

bool Printer::isPrinting() const {
    return printing;
}

bool Printer::isPaperLoaded() const {
    return paperLoaded;
}

int Printer::getTimeLeft() const {
    return timeLeft;
}

int Printer::getPrintedPages() const {
    return printedPages;
}
