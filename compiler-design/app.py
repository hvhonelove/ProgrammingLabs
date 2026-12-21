#!/usr/bin/env python3
"""Красивый интерфейс для полной таблицы операций C11.

Это не отдельная реализация: интерфейс использует готовый движок
operations.py — все 57 записей, 64 корзины, хеш-таблицу и семь процедур.

Запуск:
    python3 app.py

С JSON-файлом и автосохранением:
    python3 app.py --db teaching.json

Только чтение стандартного каталога:
    python3 app.py --readonly

Только стандартная библиотека. Python 3.9+.
"""
from __future__ import annotations

import argparse
from collections import Counter
from dataclasses import replace
import os
from pathlib import Path
import re
import shlex
import sys
import textwrap

from operations import HANDLERS, Operation, OperationTable

# ------------------------------------------------------------------ оформление

USE_COLOR = sys.stdout.isatty() and os.environ.get("NO_COLOR") is None
INTERACTIVE = sys.stdin.isatty() and sys.stdout.isatty()

RESET = "\033[0m"
BOLD = "\033[1m"
DIM = "\033[2m"
RED = "\033[31m"
GREEN = "\033[32m"
YELLOW = "\033[33m"
BLUE = "\033[34m"
MAGENTA = "\033[35m"
CYAN = "\033[36m"

ANSI_RE = re.compile(r"\033\[[0-9;]*m")
WIDTH = 76
INNER = WIDTH - 4


def paint(text: str, color: str) -> str:
    return f"{color}{text}{RESET}" if USE_COLOR else text


def vlen(text: str) -> int:
    return len(ANSI_RE.sub("", text))


def pad(text: str, width: int) -> str:
    return text + " " * max(0, width - vlen(text))


def cut(text: str, width: int) -> str:
    if vlen(text) <= width:
        return text
    return text[: max(0, width - 1)] + "…"


def clear() -> None:
    if INTERACTIVE:
        print("\033[2J\033[H", end="")


def panel(title: str, lines, color: str = CYAN) -> None:
    title_part = f" {title} " if title else ""
    top = "╭─" + title_part + "─" * max(0, WIDTH - 3 - vlen(title_part)) + "╮"
    print(paint(top, color))
    for line in lines:
        print(paint("│", color) + " " + pad(cut(line, INNER), INNER)
              + " " + paint("│", color))
    print(paint("╰" + "─" * (WIDTH - 2) + "╯", color))


def success(text: str) -> None:
    print(paint("  ✓ " + text, GREEN))


def error(text: str) -> None:
    print(paint("  ✗ " + text, RED))


def info(text: str) -> None:
    print(paint("  • " + text, DIM))


def pause() -> None:
    if not INTERACTIVE:
        return
    try:
        input(paint("  Enter — продолжить…", DIM))
    except EOFError:
        pass


def plural(n: int, one: str, few: str, many: str) -> str:
    if n % 10 == 1 and n % 100 != 11:
        return one
    if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14:
        return few
    return many


# ---------------------------------------------------------------------- ввод

def ask(prompt: str, default=None) -> str:
    suffix = f" [{default}]" if default is not None else ""
    raw = input(f"  {paint(prompt, CYAN)}{suffix} › ").strip()
    if not INTERACTIVE:
        print()
    if not raw and default is not None:
        return str(default)
    return raw


def ask_required(prompt: str, default=None) -> str:
    while True:
        value = ask(prompt, default)
        if value:
            return value
        error("Поле не может быть пустым")


def ask_int(prompt: str, default=None, allowed=None, allowed_text=None) -> int:
    while True:
        raw = ask(prompt, default)
        try:
            value = int(raw)
        except ValueError:
            error("Нужно целое число")
            continue
        if allowed is not None and value not in allowed:
            error("Допустимо: " + (allowed_text or ", ".join(map(str, allowed))))
            continue
        return value


def ask_choice(prompt: str, choices, default=None, ignore_case=False) -> str:
    shown = "/".join(choices)
    while True:
        value = ask(f"{prompt} ({shown})", default)
        for choice in choices:
            if ignore_case:
                if value.lower() == choice.lower():
                    return choice
            elif value == choice:
                return choice
        error("Допустимо: " + shown)


def confirm(prompt: str) -> bool:
    raw = ask(prompt + " [y/N]").lower()
    return raw in ("y", "yes", "д", "да")


# --------------------------------------------------------------- таблица/вид

def table_stats(table: OperationTable) -> dict:
    sizes = [len(bucket) for bucket in table.buckets]
    hist = Counter(sizes)
    hist.pop(0, None)
    return {
        "size": table.size,
        "capacity": len(table.buckets),
        "load": table.size / len(table.buckets),
        "used": sum(1 for n in sizes if n),
        "empty": sum(1 for n in sizes if not n),
        "max_chain": max(sizes) if sizes else 0,
        "hist": dict(sorted(hist.items())),
    }


def state_line(table: OperationTable) -> str:
    s = table_stats(table)
    load = f"{s['load']:.2f}"
    mode = (paint("УЧЕБНАЯ КОПИЯ", YELLOW + BOLD)
            if table.editable else paint("ТОЛЬКО ЧТЕНИЕ", RED + BOLD))
    return (
        f"  {paint(str(s['size']), CYAN)} "
        f"{plural(s['size'], 'запись', 'записи', 'записей')} · "
        f"{paint(str(s['capacity']), CYAN)} "
        f"{plural(s['capacity'], 'корзина', 'корзины', 'корзин')} · "
        f"загрузка {paint(load, CYAN)} · "
        f"max цепочка {paint(str(s['max_chain']), CYAN)} · {mode}"
    )


def table_view(records, offset: int = 0) -> None:
    header = (
        f"  {'#':>3}  {'СИМВОЛ':<11}  {'ФОРМА':<22}  "
        f"{'АРН':>4}  {'ПРИОР':>6}  {'АССОЦ':<5}  {'РАЗДЕЛ':<8}"
    )
    print(paint(header, BOLD + CYAN))
    print(paint("  " + "─" * 73, DIM))
    for i, op in enumerate(records, 1):
        lexeme = paint(pad(cut(op.lexeme, 11), 11), BOLD + CYAN)
        form = paint(pad(cut(op.form, 22), 22), YELLOW)
        print(
            f"  {offset + i:>3}  {lexeme}  {form}  {op.arity:>4}  "
            f"{op.precedence:>6}  {op.associativity:<5}  "
            f"{cut(op.section, 8):<8}"
        )


def card(op: Operation, table: OperationTable) -> None:
    rows = [
        ("Арность", table.get(op.lexeme, op.form, "arity")),
        ("Приоритет", table.get(op.lexeme, op.form, "precedence")),
        ("Ассоциативность", table.get(op.lexeme, op.form, "associativity")),
        ("Операнды", table.get(op.lexeme, op.form, "operands")),
        ("Результат", table.get(op.lexeme, op.form, "result")),
        ("Обработчик", table.get(op.lexeme, op.form, "handler")),
        ("Раздел C11", table.get(op.lexeme, op.form, "section")),
    ]
    lines = []
    for label, value in rows:
        chunks = textwrap.wrap(str(value), width=54) or [""]
        lines.append(f"{label:<18}{chunks[0]}")
        for chunk in chunks[1:]:
            lines.append(f"{'':<18}{chunk}")
    panel(f"{op.lexeme} / {op.form}", lines, color=MAGENTA)
    index = table.hash_key(op.key) % len(table.buckets)
    chain = len(table.buckets[index])
    print(paint(
        f"  корзина {index} · цепочка {chain} · ключ {op.key}", DIM
    ))


def stats_view(table: OperationTable) -> None:
    s = table_stats(table)
    hist = "  ".join(f"{k}:{v}" for k, v in s["hist"].items()) or "—"
    panel("Статистика", [
        f"{'Записей':<16}{s['size']}",
        f"{'Корзин':<16}{s['capacity']}",
        f"{'Загрузка':<16}{s['load']:.2f}",
        f"{'Занято':<16}{s['used']}  ·  пусто: {s['empty']}",
        f"{'Макс. цепочка':<16}{s['max_chain']}",
        f"{'Распределение':<16}{hist}",
    ], color=BLUE)
    print()
    print(paint("  Карта корзин: номер = ряд × 8 + столбец", DIM))
    print(paint("      " + "".join(f"{c:>4}" for c in range(8)), DIM))
    rows = (s["capacity"] + 7) // 8
    for row in range(rows):
        cells = []
        for col in range(8):
            index = row * 8 + col
            if index >= s["capacity"]:
                cells.append("    ")
                continue
            n = len(table.buckets[index])
            if n == 0:
                cells.append(paint("  · ", DIM))
            else:
                color = GREEN if n <= 2 else YELLOW if n <= 4 else RED
                cells.append(paint(f"{n:>3} ", color))
        print(f"  {row:>2}  " + "".join(cells))
    print()
    print(paint("  Самые длинные цепочки:", BOLD))
    top = sorted(
        ((len(bucket), i) for i, bucket in enumerate(table.buckets) if bucket),
        reverse=True,
    )[:5]
    shown = False
    for n, index in top:
        if n < 2:
            break
        keys = ", ".join(f"{op.lexeme}/{op.form}" for op in table.buckets[index][:4])
        if n > 4:
            keys += ", …"
        print(f"  [{index:>2}] {n}: {keys}")
        shown = True
    if not shown:
        info("коллизий нет — в каждой корзине не больше одной записи")


# ---------------------------------------------------------------------- приложение

EDITABLE_FIELDS = (
    "arity", "precedence", "associativity",
    "operands", "result", "handler", "section",
)


class App:
    def __init__(self, table: OperationTable, db_path: Path | None = None):
        self.table = table
        self.db_path = db_path

    # -------------------------------------------------------------- служебное

    def require_editable(self) -> bool:
        if self.table.editable:
            return True
        error("Стандартная таблица C11 только для чтения.")
        info("Запусти app.py без --readonly, чтобы работать с учебной копией.")
        pause()
        return False

    def after_change(self, message: str) -> None:
        if self.db_path:
            try:
                self.table.save(self.db_path)
            except OSError as exc:
                success(message)
                error(f"не удалось сохранить: {exc}")
                info("изменение осталось в памяти")
                return
            success(message)
            info(f"сохранено: {self.db_path}")
        else:
            success(message)

    def choose_from_list(self, title: str, items, default=None) -> str:
        if len(items) == 1:
            return items[0]
        print(paint(f"  {title}:", BOLD))
        for i, item in enumerate(items, 1):
            mark = "  ←" if item == default else ""
            print(f"   {i}  {item}{paint(mark, DIM)}")
        default_number = items.index(default) + 1 if default in items else 1
        number = ask_int("Номер", default_number, range(1, len(items) + 1))
        return items[number - 1]

    def choose_record(self) -> Operation | None:
        lexeme = ask_required("Символ")
        forms = sorted({op.form for op in self.table.records()
                        if op.lexeme == lexeme})
        if not forms:
            error(f"нет записей с символом {lexeme!r}")
            return None
        form = self.choose_from_list("Формы", forms)
        return self.table.require(lexeme, form)

    # ------------------------------------------------------------------ поиск

    def action_find(self) -> None:
        clear()
        panel("Поиск записи", [
            "Ключ = символ + форма.",
            "Пример: * имеет формы binary и indirection.",
        ])
        print()
        try:
            op = self.choose_record()
        except (ValueError, KeyError) as exc:
            error(str(exc))
            pause()
            return
        if op is not None:
            print()
            card(op, self.table)
        pause()

    # ----------------------------------------------------------------- каталог

    def action_list(self) -> None:
        filter_text = ""
        page = 0
        page_size = 16
        while True:
            needle = filter_text.lower()
            records = [
                op for op in self.table.records()
                if not needle or needle in op.lexeme.lower()
                or needle in op.form.lower()
            ]
            pages = max(1, (len(records) + page_size - 1) // page_size)
            page = min(page, pages - 1)
            clear()
            panel("Каталог операций", [
                f"Всего записей: {len(records)}.",
                "Фильтр ищет по символу и форме.",
            ])
            print()
            line = f"  Страница {page + 1}/{pages} · записей: {len(records)}"
            if filter_text:
                line += f" · фильтр: {filter_text!r}"
            print(paint(line, DIM))
            print()
            table_view(
                records[page * page_size:(page + 1) * page_size],
                page * page_size,
            )
            print()
            if not records:
                info("Ничего не найдено. Нажми f и оставь пусто, чтобы сбросить.")
            cmd = ask(
                "n — далее · p — назад · f — фильтр · q — выход", "n"
            ).lower()
            if cmd in ("q", "й"):
                return
            if cmd in ("n", "т", ""):
                page = min(page + 1, pages - 1)
            elif cmd in ("p", "з"):
                page = max(page - 1, 0)
            elif cmd in ("f", "а"):
                filter_text = ask("Фильтр (пусто — сбросить)", filter_text)
                page = 0
            else:
                error("n, p, f или q")
                pause()

    # -------------------------------------------------------------- добавление

    def action_add(self) -> None:
        if not self.require_editable():
            return
        clear()
        panel("Новая запись", [
            "Ключ = символ + форма.",
            "Поля в [] можно оставить по умолчанию.",
        ])
        print()
        try:
            lexeme = ask_required("Символ")
            form = ask_required("Форма")
            arity = ask_int("Арность (-1, 1, 2, 3)", 2, (-1, 1, 2, 3),
                            "-1, 1, 2, 3")
            precedence = ask_int("Приоритет (0..15)", 4, range(0, 16), "0..15")
            assoc = ask_choice("Ассоциативность", ("L", "R", "N"), "L",
                               ignore_case=True)
            operands = ask_required("Операнды", "учебные операнды")
            result = ask_required("Результат", "учебный результат")
            default_handler = {
                1: "emit_unary",
                2: "emit_binary",
                3: "emit_conditional",
                -1: "emit_call",
            }[arity]
            handler = self.choose_from_list(
                "Обработчик", sorted(HANDLERS), default=default_handler
            )
            section = ask_required("Раздел C11", "teaching")
            op = Operation(lexeme, form, arity, precedence, assoc,
                           operands, result, handler, section)
            self.table.add(op)
        except (ValueError, KeyError, PermissionError) as exc:
            error(str(exc))
            pause()
            return
        print()
        self.after_change(f"добавлено: {op.lexeme!r} / {op.form!r}")
        card(op, self.table)
        pause()

    # ---------------------------------------------------------------- изменение

    def action_edit(self) -> None:
        if not self.require_editable():
            return
        clear()
        panel("Изменить поле", ["Ключ (символ + форма) не меняется."])
        print()
        try:
            op = self.choose_record()
            if op is None:
                pause()
                return
            print()
            card(op, self.table)
            print()
            print(paint("  Что изменить?", BOLD))
            for i, field in enumerate(EDITABLE_FIELDS, 1):
                value = cut(str(getattr(op, field)), 46)
                print(f"   {i}  {field:<14} {value}")
            number = ask_int("Номер поля", 1, range(1, len(EDITABLE_FIELDS) + 1))
            field = EDITABLE_FIELDS[number - 1]
            if field == "arity":
                value = ask_int("Новое значение", op.arity, (-1, 1, 2, 3),
                                "-1, 1, 2, 3")
            elif field == "precedence":
                value = ask_int("Новое значение", op.precedence,
                                range(0, 16), "0..15")
            elif field == "associativity":
                value = ask_choice("Новое значение", ("L", "R", "N"),
                                   op.associativity, ignore_case=True)
            elif field == "handler":
                value = self.choose_from_list(
                    "Обработчик", sorted(HANDLERS), default=op.handler
                )
            else:
                info(f"сейчас: {getattr(op, field)}")
                value = ask_required("Новое значение")
            self.table.set(op.lexeme, op.form, field, value)
        except (ValueError, KeyError, PermissionError) as exc:
            error(str(exc))
            pause()
            return
        print()
        self.after_change(f"{field} = {value}")
        card(self.table.require(op.lexeme, op.form), self.table)
        pause()

    # ----------------------------------------------------------------- удаление

    def action_delete(self) -> None:
        if not self.require_editable():
            return
        clear()
        panel("Удалить запись", ["Запись будет убрана из корзины."])
        print()
        try:
            op = self.choose_record()
            if op is None:
                pause()
                return
            print()
            card(op, self.table)
            if not confirm(f"Удалить {op.lexeme!r} / {op.form!r}?"):
                info("отменено")
                pause()
                return
            self.table.delete(op.lexeme, op.form)
        except (ValueError, KeyError, PermissionError) as exc:
            error(str(exc))
            pause()
            return
        self.after_change("удалено")
        info(f"записей: {self.table.size}")
        pause()

    # ------------------------------------------------------------- реорганизация

    def action_reorganize(self) -> None:
        if not self.require_editable():
            return
        clear()
        s = table_stats(self.table)
        buckets_word = plural(s["capacity"], "корзина", "корзины", "корзин")
        panel("Перестроить таблицу", [
            f"Сейчас: {s['capacity']} {buckets_word}, "
            f"max цепочка {s['max_chain']}.",
            "Все записи будут разложены заново.",
        ])
        print()
        try:
            capacity = ask_int("Новая ёмкость", s["capacity"] * 2)
            old_capacity, new_capacity = self.table.reorganize(capacity)
        except (ValueError, KeyError, PermissionError) as exc:
            error(str(exc))
            pause()
            return
        new = table_stats(self.table)
        self.after_change(
            f"перестроено: {old_capacity} → {new_capacity} корзин"
        )
        info(f"max цепочка: {s['max_chain']} → {new['max_chain']}")
        pause()

    # -------------------------------------------------------------- статистика

    def action_stats(self) -> None:
        clear()
        panel("Статистика таблицы", [
            "Стандартный каталог: 64 корзины.",
            "Цвет: зелёный 1–2, жёлтый 3–4, красный 5+.",
        ])
        print()
        stats_view(self.table)
        pause()

    # ------------------------------------------------------------- диспетчер

    def action_dispatch(self) -> None:
        clear()
        panel("Диспетчеризация", [
            "Запись хранит имя обработчика.",
            "Диспетчер вызывает его и печатает учебное IR.",
        ])
        print()
        try:
            op = self.choose_record()
            if op is None:
                pause()
                return
            print()
            card(op, self.table)
            print()
            if op.arity == -1:
                raw = ask_required("Операнды через пробел")
            else:
                raw = ask_required(
                    f"Операнды через пробел (нужно {op.arity})"
                )
            operands = tuple(shlex.split(raw))
            result = self.table.dispatch(op.lexeme, op.form, *operands)
        except (ValueError, KeyError) as exc:
            error(str(exc))
            pause()
            return
        print()
        panel("Результат", [
            f"обработчик: {op.handler}",
            f"IR: {result}",
        ], color=GREEN)
        pause()

    # -------------------------------------------------------------------- файл

    def action_save(self) -> None:
        clear()
        panel("Сохранить в JSON", ["Файл можно потом загрузить командой 10."])
        print()
        default = str(self.db_path) if self.db_path else "teaching.json"
        path = Path(ask("Файл", default)).expanduser()
        try:
            self.table.save(path)
        except OSError as exc:
            error(f"не удалось сохранить: {exc}")
            pause()
            return
        self.db_path = path
        success(f"сохранено: {path}")
        info("автосохранение включено")
        pause()

    def action_load(self) -> None:
        clear()
        panel("Загрузить из JSON", ["Файл откроется в текущем режиме."])
        print()
        default = str(self.db_path) if self.db_path else "teaching.json"
        path = Path(ask("Файл", default)).expanduser()
        try:
            table = OperationTable.load(
                path, editable=self.table.editable
            )
        except (OSError, ValueError, KeyError) as exc:
            error(f"не удалось загрузить: {exc}")
            pause()
            return
        self.table = table
        self.db_path = path
        success(f"загружено: {path}")
        info(f"записей: {table.size} · корзин: {len(table.buckets)}")
        info("автосохранение включено")
        pause()

    # ------------------------------------------------------------------- сброс

    def action_reset(self) -> None:
        clear()
        panel("Сбросить каталог", [
            "Таблица вернётся к стандартным 57 записям C11.",
            "Все добавленные и изменённые записи будут потеряны.",
        ])
        print()
        if not confirm("Сбросить таблицу?"):
            info("отменено")
            pause()
            return
        self.table = OperationTable.initialize(editable=self.table.editable)
        self.after_change("каталог восстановлен: 57 записей, 64 корзины")
        pause()

    # ------------------------------------------------------------ демонстрация

    def action_demo(self) -> None:
        clear()
        demo = OperationTable.initialize(editable=True)
        panel("Демонстрация", [
            "Работаем на отдельной копии: ваша таблица не изменится.",
            "Шаги: поиск, добавление, изменение, rehash, удаление, диспетчер.",
        ])
        pause()

        def step(number: int, title: str) -> None:
            clear()
            print(paint(f"  Шаг {number}. {title}", BOLD + MAGENTA))
            print(paint("  " + "─" * 66, DIM))
            print()

        step(1, "Один символ — две разные записи")
        card(demo.require("*", "binary"), demo)
        print()
        card(demo.require("*", "indirection"), demo)
        pause()

        step(2, "Добавим учебную запись @ / teaching")
        new = replace(demo.require("+", "binary"),
                      lexeme="@", form="teaching")
        demo.add(new)
        success("запись добавлена")
        card(new, demo)
        pause()

        step(3, "Изменим приоритет")
        demo.set("@", "teaching", "precedence", 5)
        success("precedence = 5")
        card(demo.require("@", "teaching"), demo)
        pause()

        step(4, "Перестроим таблицу 64 → 128")
        old = table_stats(demo)
        demo.reorganize(128)
        new_stats = table_stats(demo)
        success("перестроено: 64 → 128 корзин")
        info(f"max цепочка: {old['max_chain']} → {new_stats['max_chain']}")
        stats_view(demo)
        pause()

        step(5, "Удалим учебную запись")
        demo.delete("@", "teaching")
        success("запись удалена")
        stats_view(demo)
        pause()

        step(6, "Диспетчеризация")
        op = demo.require("+", "binary")
        result = demo.dispatch("+", "binary", "a", "b")
        panel("Результат", [
            f"handler: {op.handler}",
            f"IR: {result}",
        ], color=GREEN)
        pause()

        clear()
        panel("Готово", [
            "Это все операции задания:",
            "поиск, добавление, чтение, изменение,",
            "удаление и реорганизация.",
            "",
            "Плюс показана связь записи с обработчиком.",
            "Ваша таблица не изменилась — работали на копии.",
        ])
        pause()

    # ------------------------------------------------------------------ помощь

    def action_help(self) -> None:
        clear()
        panel("Кратко о таблице", [
            "Запись описывает один оператор C.",
            "Ключ = символ + форма: * / binary и * / indirection — разное.",
            "Хеш превращает ключ в номер корзины.",
            "В одной корзине может быть цепочка записей.",
            "Поиск сравнивает ключ целиком, поэтому коллизия не путает.",
            "1–5 — операции с записями, 6 — перестройка, 7 — карта корзин.",
            "8 — диспетчер, 9–10 — файл, 11 — сброс, 12 — демонстрация.",
        ])
        print()
        panel("Почему это работает", [
            "FNV-1a даёт число, остаток от деления на 64 — корзина.",
            "Средний поиск O(1 + α), худший — O(n).",
            "reorganize создаёт новый массив корзин и раскладывает всё заново.",
            "Обработчик — имя функции в HANDLERS, а не машинный код.",
        ], color=BLUE)
        pause()

    # -------------------------------------------------------------------- меню

    def main_menu(self) -> None:
        menu = [
            ("1", "Найти запись", self.action_find),
            ("2", "Каталог операций", self.action_list),
            ("3", "Добавить запись", self.action_add),
            ("4", "Изменить поле", self.action_edit),
            ("5", "Удалить запись", self.action_delete),
            ("6", "Перестроить таблицу", self.action_reorganize),
            ("7", "Статистика и карта корзин", self.action_stats),
            ("8", "Диспетчеризация", self.action_dispatch),
            ("9", "Сохранить в JSON", self.action_save),
            ("10", "Загрузить из JSON", self.action_load),
            ("11", "Сбросить каталог", self.action_reset),
            ("12", "Демонстрация", self.action_demo),
            ("?", "Помощь", self.action_help),
        ]
        while True:
            clear()
            panel("C11 · Таблица операций", [
                "Полная версия: все операции C11.",
                "Ключ = символ + форма. Один символ — разные операции.",
            ])
            print()
            print(state_line(self.table))
            if self.db_path:
                print(paint(f"  файл: {self.db_path} (автосохранение)", DIM))
            print()
            for key, label, _ in menu:
                print(f"  {paint(key.rjust(2), YELLOW + BOLD)}  {label}")
            print()
            print(paint("   0  Выход", DIM))
            print()
            choice = ask("Выбор")
            if not choice:
                continue
            if choice == "0":
                print()
                print(paint("  До встречи!", CYAN))
                return
            action = next((a for k, _, a in menu if k == choice), None)
            if action is None:
                error("нет такого пункта")
                pause()
                continue
            try:
                action()
            except (KeyboardInterrupt, EOFError):
                raise
            except Exception as exc:  # меню не должно падать из-за одной команды
                error(f"{type(exc).__name__}: {exc}")
                pause()


# ------------------------------------------------------------------------ запуск

def main(argv=None) -> int:
    global USE_COLOR
    parser = argparse.ArgumentParser(
        description="Красивый интерфейс для полной таблицы операций C11.",
        epilog=(
            "Примеры:\n"
            "  python3 app.py\n"
            "  python3 app.py --db teaching.json\n"
            "  python3 app.py --readonly\n"
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("--db", type=Path, help="JSON-файл таблицы")
    parser.add_argument("--readonly", action="store_true",
                        help="стандартная таблица только для чтения")
    parser.add_argument("--no-color", action="store_true",
                        help="без ANSI-цветов")
    args = parser.parse_args(argv)

    if args.no_color or os.environ.get("NO_COLOR") is not None:
        USE_COLOR = False
    if not sys.stdout.isatty():
        USE_COLOR = False

    try:
        if args.db:
            if args.db.exists():
                table = OperationTable.load(
                    args.db, editable=not args.readonly
                )
            else:
                table = OperationTable.initialize(
                    editable=not args.readonly
                )
                table.save(args.db)
        else:
            table = OperationTable.initialize(editable=not args.readonly)
    except (OSError, ValueError, KeyError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        if args.readonly:
            print("Подсказка: изменённый JSON открывается без --readonly.",
                  file=sys.stderr)
        return 2

    app = App(table, args.db)
    try:
        app.main_menu()
    except (KeyboardInterrupt, EOFError):
        print()
        print(paint("  Выход.", DIM))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
