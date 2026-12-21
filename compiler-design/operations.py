#!/usr/bin/env python3
"""C11 operation catalogue and table management; Python 3, standard library only.
The dispatch output is an educational IR description, not executable machine code.
"""
from __future__ import annotations
import argparse
from dataclasses import asdict, dataclass, fields, replace
import json
from pathlib import Path
import shlex
import sys
from typing import Callable


@dataclass(frozen=True)
class Operation:
    lexeme: str
    form: str
    arity: int                 # -1 means a variable-size syntactic operand list
    precedence: int            # 0 is primary/non-expression; 1..15: strongest to weakest
    associativity: str        # L, R, N (not a chaining operator)
    operands: str
    result: str
    handler: str
    section: str

    @property
    def key(self) -> tuple[str, str]:
        return self.lexeme, self.form


def emit_unary(op: Operation, args: tuple[str, ...]) -> str:
    return f"UNARY[{op.form}:{op.lexeme}]({args[0]})"


def emit_binary(op: Operation, args: tuple[str, ...]) -> str:
    return f"BINARY[{op.lexeme}]({args[0]}, {args[1]})"


def emit_postfix(op: Operation, args: tuple[str, ...]) -> str:
    return f"POSTFIX[{op.lexeme}]({args[0]})"


def emit_access(op: Operation, args: tuple[str, ...]) -> str:
    return f"ACCESS[{op.lexeme}]({', '.join(args)})"


def emit_call(op: Operation, args: tuple[str, ...]) -> str:
    return f"CALL({args[0]}; args=[{', '.join(args[1:])}])"


def emit_cast(op: Operation, args: tuple[str, ...]) -> str:
    return f"CAST[{args[0]}]({args[1]})"


def emit_size(op: Operation, args: tuple[str, ...]) -> str:
    return f"TYPE_QUERY[{op.lexeme}:{op.form}]({args[0]})"


def emit_short_circuit(op: Operation, args: tuple[str, ...]) -> str:
    # Operands are symbolic AST references; they are not evaluated by Python.
    return f"SHORT_CIRCUIT[{op.lexeme}](first={args[0]}, deferred={args[1]})"


def emit_conditional(op: Operation, args: tuple[str, ...]) -> str:
    return f"BRANCH(cond={args[0]}, then={args[1]}, else={args[2]})"


def emit_assignment(op: Operation, args: tuple[str, ...]) -> str:
    return f"STORE[{op.lexeme}](address_once={args[0]}, value={args[1]})"


def emit_sequence(op: Operation, args: tuple[str, ...]) -> str:
    return f"SEQUENCE(discard={args[0]}, result={args[1]})"


def emit_primary(op: Operation, args: tuple[str, ...]) -> str:
    return f"PRIMARY[{op.form}]({', '.join(args)})"


HANDLERS: dict[str, Callable[[Operation, tuple[str, ...]], str]] = {
    f.__name__: f for f in (
        emit_unary, emit_binary, emit_postfix, emit_access, emit_call, emit_cast,
        emit_size, emit_short_circuit, emit_conditional, emit_assignment,
        emit_sequence, emit_primary)
}


def make_catalogue() -> tuple[Operation, ...]:
    """All expression operators in C11 6.5, plus explicitly labelled constructs."""
    rows: list[Operation] = []
    def add(lex: str, form: str, arity: int, p: int, assoc: str,
            operands: str, result: str, handler: str, section: str) -> None:
        rows.append(Operation(lex, form, arity, p, assoc, operands, result,
                              handler, section))
    add('[]', 'subscript', 2, 1, 'L',
        'Указатель на полный объектный тип и целое, в любом порядке; индекс в допустимом объекте/массиве.',
        'Тип элемента; lvalue.', 'emit_access', '6.5.2.1')
    add('()', 'call', -1, 1, 'L',
        'Указатель на функцию (designator преобразуется); аргументы по прототипу, varargs с default promotions; return void или полный объектный тип кроме массива.',
        'Объявленный тип результата функции; не lvalue.', 'emit_call', '6.5.2.2')
    for lex, form, rule in [('.', 'member', 'Структура/объединение и имя существующего поля.'),
                            ('->', 'pointer_member', 'Указатель на структуру/объединение и имя существующего поля.')]:
        add(lex, form, 2, 1, 'L', rule,
            'Тип поля с квалификаторами агрегата; для -> lvalue, для . lvalue, если левый операнд lvalue.',
            'emit_access', '6.5.2.3')
    inc_rule = 'Модифицируемое lvalue вещественного типа или указателя на полный объект; не complex; указательная арифметика в допустимых границах.'
    for lex in ('++', '--'):
        add(lex, 'postfix', 1, 1, 'L', inc_rule,
            'Прежнее значение; тип после lvalue conversion; не lvalue.', 'emit_postfix', '6.5.2.4')
        add(lex, 'prefix', 1, 2, 'R', inc_rule,
            'Обновленное значение; тип после lvalue conversion; не lvalue.', 'emit_unary', '6.5.3.1')
    add('&', 'address', 1, 2, 'R',
        'Designator функции, результат [] или унарного *, либо lvalue не bit-field и не объект register.',
        'Указатель на тип обозначенного объекта/функции.', 'emit_unary', '6.5.3.2')
    add('*', 'indirection', 1, 2, 'R', 'Указатель; при вычислении должен быть допустим для разыменования.',
        'Тип адресуемого объекта (lvalue) или designator функции.', 'emit_unary', '6.5.3.2')
    for lex in ('+', '-'):
        add(lex, 'unary', 1, 2, 'R', 'Арифметический тип, включая complex; integer promotions.',
            'Тип после integer promotions.', 'emit_unary', '6.5.3.3')
    add('~', 'unary', 1, 2, 'R', 'Целочисленный тип; integer promotions.',
        'Тип после integer promotions.', 'emit_unary', '6.5.3.3')
    add('!', 'unary', 1, 2, 'R', 'Скалярный тип (арифметический или указатель).',
        'int; значение 0 или 1.', 'emit_unary', '6.5.3.3')
    add('sizeof', 'expression', 1, 2, 'R',
        'Выражение полного объектного типа, не bit-field; функция и void запрещены. Обычно не вычисляется; VLA — особый случай.',
        'size_t; размер в байтах C.', 'emit_size', '6.5.3.4')
    add('sizeof', 'type', 1, 2, 'R', 'Имя полного объектного типа в скобках; VLA допускается.',
        'size_t; размер в байтах C.', 'emit_size', '6.5.3.4')
    add('_Alignof', 'type', 1, 2, 'R', 'Имя полного объектного типа в скобках; форма с выражением не является C11.',
        'size_t; константное требование выравнивания.', 'emit_size', '6.5.3.4')
    add('()', 'cast', 2, 2, 'R',
        'Имя scalar типа и scalar выражение либо целевой void; прямые pointer↔floating преобразования запрещены.',
        'Заданный тип; не lvalue.', 'emit_cast', '6.5.4')
    arithmetic = 'Два арифметических операнда; usual arithmetic conversions (UAC).'
    integer = 'Два целочисленных операнда; UAC.'
    for lex in ('*', '/'):
        add(lex, 'binary', 2, 3, 'L', arithmetic + (' Делитель не ноль.' if lex == '/' else ''),
            'Общий арифметический тип UAC.', 'emit_binary', '6.5.5')
    add('%', 'binary', 2, 3, 'L', integer + ' Делитель не ноль; частное представимо.',
        'Общий целочисленный тип UAC.', 'emit_binary', '6.5.5')
    add('+', 'binary', 2, 4, 'L',
        'Два arithmetic; либо указатель на полный объект и целое в любом порядке. Сумма двух указателей запрещена.',
        'Тип UAC либо тип указателя.', 'emit_binary', '6.5.6')
    add('-', 'binary', 2, 4, 'L',
        'Два arithmetic; либо указатель на полный объект минус целое; либо два указателя на совместимые полные объектные типы одного массива (включая one-past).',
        'Тип UAC; указатель; при разности указателей ptrdiff_t.', 'emit_binary', '6.5.6')
    for lex in ('<<', '>>'):
        add(lex, 'binary', 2, 5, 'L',
            'Два целых с отдельными integer promotions; 0 ≤ счетчик < ширины продвинутого левого типа. Для signed сдвигов действуют дополнительные ограничения/implementation-defined случаи.',
            'Тип продвинутого левого операнда.', 'emit_binary', '6.5.7')
    for lex in ('<', '<=', '>', '>='):
        add(lex, 'binary', 2, 6, 'L',
            'Два real (не complex), либо указатели на совместимые объектные типы; определенные сравнения адресов ограничены правилами одного агрегата/массива.',
            'int; 0 или 1.', 'emit_binary', '6.5.8')
    for lex in ('==', '!='):
        add(lex, 'binary', 2, 7, 'L',
            'Два arithmetic; совместимые указатели; object/incomplete pointer и void pointer; pointer и null pointer constant.',
            'int; 0 или 1.', 'emit_binary', '6.5.9')
    for lex, p, sec in [('&', 8, '6.5.10'), ('^', 9, '6.5.11'), ('|', 10, '6.5.12')]:
        add(lex, 'binary', 2, p, 'L', integer,
            'Общий целочисленный тип UAC.', 'emit_binary', sec)
    for lex, p, sec in [('&&', 11, '6.5.13'), ('||', 12, '6.5.14')]:
        add(lex, 'binary', 2, p, 'L', 'Два скалярных операнда; правый вычисляется при необходимости.',
            'int; 0 или 1.', 'emit_short_circuit', sec)
    add('?:', 'conditional', 3, 13, 'R',
        'Первый scalar; ветви: arithmetic; одинаковый struct/union; оба void; совместимые pointers; pointer/null; object pointer/void pointer.',
        'UAC, struct/union, void либо общий указатель с объединенными квалификаторами адресуемых типов; не lvalue.',
        'emit_conditional', '6.5.15')
    assignment = 'Слева modifiable lvalue; '
    add('=', 'assignment', 2, 14, 'R', assignment +
        'arithmetic←arithmetic; совместимые struct/union; совместимые pointers без потери квалификаторов адресуемого типа; object/void pointers с сохранением квалификаторов; pointer←null; _Bool←pointer. Atomic версии допускаются.',
        'Тип левого после lvalue conversion; не lvalue.', 'emit_assignment', '6.5.16.1')
    for lex in ('*=', '/=', '%=', '+=', '-=', '<<=', '>>=', '&=', '^=', '|='):
        if lex in ('+=', '-='):
            rule = 'arithmetic и arithmetic либо pointer на полный объект и integer.'
        elif lex in ('%=', '<<=', '>>=', '&=', '^=', '|='):
            rule = 'целые; ограничения соответствующей бинарной операции.'
        else:
            rule = 'арифметические; ограничения соответствующей бинарной операции.'
        add(lex, 'assignment', 2, 14, 'R', assignment + rule +
            ' Адрес левого вычисляется один раз; atomic lvalue — RMW seq_cst.',
            'Тип левого после lvalue conversion; не lvalue.', 'emit_assignment', '6.5.16.2')
    add(',', 'sequence', 2, 15, 'L', 'Выражения, допускаемые грамматикой; левое вычисляется перед правым.',
        'Тип/значение правого; не lvalue.', 'emit_sequence', '6.5.17')
    add('()', 'group', 1, 0, 'N', 'Произвольное выражение в скобках; это primary expression, не отдельная операция.',
        'Тип, значение и категория внутреннего выражения.', 'emit_primary', '6.5.1')
    add('(type){...}', 'compound_literal', 2, 1, 'N',
        'Имя полного объектного типа или массива неизвестного размера (не VLA), список инициализаторов по 6.7.9.',
        'lvalue безымянного объекта заданного/выведенного типа.', 'emit_primary', '6.5.2.5')
    add('_Generic', 'generic_selection', -1, 0, 'N',
        'Управляющее выражение и список type:expression/default; совместимые типы не повторяются; не более одного default. Управляющее выражение не вычисляется.',
        'Тип, значение и категория выбранного выражения.', 'emit_primary', '6.5.1.1')
    # Preprocessing operators have no expression precedence; 0 means N/A here.
    add('#', 'stringize', 1, 0, 'N', 'Параметр function-like macro в replacement list.',
        'Строковый литерал после экранирования и нормализации пробелов.', 'emit_primary', '6.10.3.2')
    add('##', 'token_paste', 2, 0, 'N', 'Два preprocessing tokens/placemarkers в replacement list; результат должен быть допустимым pp-token.',
        'Склеенный preprocessing token; порядок нескольких ## не задан.', 'emit_primary', '6.10.3.3')
    for form in ('identifier', 'parenthesized_identifier'):
        add('defined', form, 1, 0, 'N', 'Имя макроса в условии #if/#elif; не обычное выражение C.',
            'Целочисленная константа 0 или 1 для препроцессора.', 'emit_primary', '6.10.1')
    add('_Pragma', 'pragma', 1, 0, 'N', 'Один строковый литерал в скобках; destringize и обработка как #pragma.',
        'Директива; сама конструкция удаляется из потока токенов.', 'emit_primary', '6.10.9')
    return tuple(rows)


CATALOGUE = make_catalogue()
FIELD_NAMES = frozenset(f.name for f in fields(Operation))


def validate(op: Operation) -> None:
    for name in ('lexeme', 'form', 'operands', 'result', 'handler', 'section'):
        value = getattr(op, name)
        if not isinstance(value, str) or not value.strip():
            raise ValueError(f'{name}: требуется непустая строка')
    if type(op.arity) is not int or op.arity not in (-1, 1, 2, 3):
        raise ValueError('arity: ожидается -1, 1, 2 или 3')
    if type(op.precedence) is not int or not 0 <= op.precedence <= 15:
        raise ValueError('precedence: ожидается целое 0..15')
    if op.associativity not in ('L', 'R', 'N'):
        raise ValueError('associativity: ожидается L, R или N')
    if op.handler not in HANDLERS:
        raise ValueError('handler: неизвестная процедура')
    if op.arity == -1 and op.handler not in ('emit_call', 'emit_primary'):
        raise ValueError('arity=-1 требует вариативного обработчика')
    expected = {'emit_unary': 1, 'emit_binary': 2, 'emit_postfix': 1,
                'emit_access': 2, 'emit_cast': 2, 'emit_size': 1,
                'emit_short_circuit': 2, 'emit_conditional': 3,
                'emit_assignment': 2, 'emit_sequence': 2}
    if op.handler in expected and op.arity != expected[op.handler]:
        raise ValueError('arity не соответствует обработчику')


class OperationTable:
    """Separate chaining hash table. Bucket positions are never external links."""
    def __init__(self, capacity: int = 16, *, editable: bool = False):
        if type(capacity) is not int or capacity < 1:
            raise ValueError('capacity должна быть положительным целым')
        self.buckets: list[list[Operation]] = [[] for _ in range(capacity)]
        self.editable = editable
        self.size = 0

    @staticmethod
    def hash_key(key: tuple[str, str]) -> int:
        # Length-prefixed UTF-8 fields avoid ambiguous concatenation.
        h = 2166136261
        for part in key:
            data = part.encode('utf-8')
            for byte in len(data).to_bytes(4, 'big') + data:
                h = ((h ^ byte) * 16777619) & 0xffffffff
        return h

    @staticmethod
    def _key(lexeme: str, form: str) -> tuple[str, str]:
        if not all(isinstance(v, str) and v.strip() for v in (lexeme, form)):
            raise ValueError('Ключ: lexeme и form должны быть непустыми строками')
        return lexeme, form

    def _bucket(self, key: tuple[str, str]) -> list[Operation]:
        return self.buckets[self.hash_key(key) % len(self.buckets)]

    def find(self, lexeme: str, form: str) -> Operation | None:
        key = self._key(lexeme, form)
        return next((op for op in self._bucket(key) if op.key == key), None)

    def require(self, lexeme: str, form: str) -> Operation:
        op = self.find(lexeme, form)
        if op is None:
            raise KeyError(f'Нет записи {lexeme!r}/{form}')
        return op

    def _insert(self, op: Operation) -> None:
        validate(op)
        if self.find(*op.key) is not None:
            raise ValueError(f'Повтор ключа {op.key}')
        self._bucket(op.key).append(op)
        self.size += 1

    @classmethod
    def initialize(cls, *, editable: bool = False) -> 'OperationTable':
        table = cls(64, editable=editable)
        for op in CATALOGUE:
            table._insert(op)
        return table

    def teaching_copy(self) -> 'OperationTable':
        table = OperationTable(len(self.buckets), editable=True)
        for op in self.records():
            table._insert(op)
        return table

    def _allow_mutation(self) -> None:
        if not self.editable:
            raise PermissionError('Статическая таблица: нужна учебная копия (--editable)')

    def add(self, op: Operation) -> None:
        self._allow_mutation()
        self._insert(op)

    def get(self, lexeme: str, form: str, attribute: str):
        if attribute not in FIELD_NAMES:
            raise ValueError(f'Неизвестный атрибут: {attribute}')
        return getattr(self.require(lexeme, form), attribute)

    def set(self, lexeme: str, form: str, attribute: str, value) -> None:
        self._allow_mutation()
        if attribute not in FIELD_NAMES:
            raise ValueError(f'Неизвестный атрибут: {attribute}')
        if attribute in ('lexeme', 'form'):
            raise ValueError('Ключ неизменяем; используйте delete/add')
        old = self.require(lexeme, form)
        new = replace(old, **{attribute: value})
        validate(new)                    # No changes until validation succeeds.
        bucket = self._bucket(old.key)
        bucket[bucket.index(old)] = new

    def delete(self, lexeme: str, form: str) -> None:
        self._allow_mutation()
        op = self.require(lexeme, form)
        self._bucket(op.key).remove(op)
        self.size -= 1

    def records(self) -> list[Operation]:
        return sorted((op for bucket in self.buckets for op in bucket),
                      key=lambda op: op.key)

    def reorganize(self, capacity: int | None = None) -> tuple[int, int]:
        self._allow_mutation()
        new_capacity = len(self.buckets) * 2 if capacity is None else capacity
        if type(new_capacity) is not int or new_capacity < 1:
            raise ValueError('capacity должна быть положительным целым')
        if new_capacity == len(self.buckets):
            raise ValueError('Новая capacity должна отличаться от прежней')
        old_capacity = len(self.buckets)
        replacement = OperationTable(new_capacity, editable=self.editable)
        for op in self.records():
            replacement._insert(op)     # Rehash every key into a new bucket array.
        self.buckets, self.size = replacement.buckets, replacement.size
        return old_capacity, new_capacity

    def dispatch(self, lexeme: str, form: str, *operands: str) -> str:
        op = self.require(lexeme, form)
        if op.arity != -1 and len(operands) != op.arity:
            raise ValueError(f'Нужно операндов: {op.arity}')
        if op.arity == -1:
            minimum = 2 if op.form == 'generic_selection' else 1
            if len(operands) < minimum:
                raise ValueError(f'Нужно не меньше {minimum} синтаксических операндов')
        if any(not isinstance(v, str) or not v.strip() for v in operands):
            raise ValueError('Операнды должны быть непустыми символическими ссылками')
        return HANDLERS[op.handler](op, tuple(operands))

    def save(self, path: Path) -> None:
        data = {'standard': 'C11', 'capacity': len(self.buckets),
                'records': [asdict(op) for op in self.records()]}
        temp = path.with_suffix(path.suffix + '.tmp')
        temp.write_text(json.dumps(data, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')
        temp.replace(path)

    @classmethod
    def load(cls, path: Path, *, editable: bool = False) -> 'OperationTable':
        data = json.loads(path.read_text(encoding='utf-8'))
        if not isinstance(data, dict):
            raise ValueError('Корень JSON должен быть объектом таблицы')
        if data.get('standard') != 'C11':
            raise ValueError('Ожидается каталог C11')
        if 'capacity' not in data:
            raise ValueError('В JSON отсутствует capacity')
        if not isinstance(data.get('records'), list):
            raise ValueError('records должен быть массивом записей')
        table = cls(data['capacity'], editable=editable)
        for row in data['records']:
            if not isinstance(row, dict) or set(row) != FIELD_NAMES:
                raise ValueError('Каждая запись JSON должна содержать все поля Operation')
            table._insert(Operation(**row))
        if not editable and table.records() != sorted(CATALOGUE, key=lambda op: op.key):
            raise ValueError('Измененный каталог разрешен только в учебном режиме')
        return table


class PersistenceError(OSError):
    """A command changed memory, but its database could not be saved."""


def execute(table: OperationTable, tokens: list[str], *,
            persist: Callable[[], None] | None = None) -> bool:
    """Shared CLI/menu command interpreter; returns True if the table changed."""
    def changed(message: str) -> bool:
        # With a database, report success only after its atomic replacement.
        # If saving fails, the caller decides how to report the in-memory change.
        if persist is not None:
            try:
                persist()
            except OSError as error:
                raise PersistenceError(str(error)) from error
        print(message)
        return True

    if not tokens:
        raise ValueError('Пустая команда')
    cmd, *args = tokens
    if cmd == 'list' and not args:
        print(json.dumps([asdict(op) for op in table.records()], ensure_ascii=False, indent=2))
    elif cmd == 'find' and len(args) == 2:
        op = table.find(*args)
        print(json.dumps(asdict(op), ensure_ascii=False) if op else 'NOT FOUND')
    elif cmd == 'get' and len(args) == 3:
        print(table.get(*args))
    elif cmd == 'set' and len(args) == 4:
        lexeme, form, attribute, value = args
        if attribute in ('arity', 'precedence'):
            value = int(value)
        table.set(lexeme, form, attribute, value)
        return changed('UPDATED')
    elif cmd == 'delete' and len(args) == 2:
        table.delete(*args)
        return changed('DELETED')
    elif cmd == 'add' and len(args) == 1:
        table.add(Operation(**json.loads(args[0])))
        return changed('ADDED')
    elif cmd == 'reorganize' and len(args) <= 1:
        old, new = table.reorganize(int(args[0]) if args else None)
        return changed(f'REHASH {old} -> {new}; records={table.size}')
    elif cmd == 'dispatch' and len(args) >= 2:
        print(table.dispatch(args[0], args[1], *args[2:]))
    else:
        raise ValueError('Команда/число аргументов неверны; см. --help или README.md')
    return False


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, epilog=(
        'Команды: initialize, list, find LEX FORM, get LEX FORM ATTR, '
        'set LEX FORM ATTR VALUE, delete LEX FORM, add JSON, reorganize [N], '
        'dispatch LEX FORM ARG..., menu. --editable обязателен для учебных изменений.'))
    parser.add_argument('--db', type=Path, help='Файл учебной таблицы JSON (необязателен)')
    parser.add_argument('--editable', action='store_true')
    parser.add_argument('command', nargs='?', default='menu')
    parser.add_argument('args', nargs=argparse.REMAINDER)
    ns = parser.parse_args(argv)
    try:
        if ns.command == 'initialize':
            if ns.args:
                raise ValueError('initialize не принимает аргументов')
            table = OperationTable.initialize(editable=ns.editable)
            if ns.db:
                table.save(ns.db)
            print(f'INITIALIZED C11 records={table.size}; editable={table.editable}')
            return 0
        table = (OperationTable.load(ns.db, editable=ns.editable)
                 if ns.db and ns.db.exists() else OperationTable.initialize(editable=ns.editable))
        persist = (lambda: table.save(ns.db)) if ns.db else None
        if ns.command == 'menu':
            print('C11: list/find/get/set/add/delete/reorganize/dispatch; help; quit')
            print('Учебная копия' if table.editable else 'Статическая таблица: только чтение')
            for line in sys.stdin:
                try:
                    tokens = shlex.split(line)
                    if tokens == ['quit']:
                        break
                    if tokens == ['help']:
                        print(parser.epilog)
                    else:
                        execute(table, tokens, persist=persist)
                except PersistenceError as error:
                    print(f'ERROR: изменение не сохранено: {error}; '
                          'текущая таблица остается в памяти, меню продолжает работу')
                except (ValueError, KeyError, PermissionError, TypeError) as error:
                    print(f'ERROR: {error}')
            return 0
        execute(table, [ns.command, *ns.args], persist=persist)
        return 0
    except (ValueError, KeyError, PermissionError, TypeError, OSError) as error:
        print(f'ERROR: {error}', file=sys.stderr)
        return 2


if __name__ == '__main__':
    raise SystemExit(main())
