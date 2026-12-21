#!/usr/bin/env python3
"""Independent expected inputs/results plus library and real CLI checks."""
import contextlib
from dataclasses import asdict, replace
import io
import json
from pathlib import Path
import subprocess
import sys
import tempfile
from operations import CATALOGUE, HANDLERS, OperationTable, main

HERE = Path(__file__).resolve().parent
RESULTS = []


def check(name, expected, action):
    try:
        actual = action()
    except Exception as exc:
        actual = type(exc).__name__
    ok = actual == expected
    RESULTS.append((name, expected, actual, ok))
    print(f'{len(RESULTS):02d}. {name}\n  expected={expected!r}\n  actual  ={actual!r}\n  {"PASS" if ok else "FAIL"}')


def run():
    static = OperationTable.initialize()
    table = static.teaching_copy()
    # Independent specification list; do not derive expected keys from CATALOGUE.
    expected = {
        ('[]', 'subscript'), ('()', 'call'), ('.', 'member'), ('->', 'pointer_member'),
        ('++', 'postfix'), ('--', 'postfix'), ('++', 'prefix'), ('--', 'prefix'),
        ('&', 'address'), ('*', 'indirection'), ('+', 'unary'), ('-', 'unary'),
        ('~', 'unary'), ('!', 'unary'), ('sizeof', 'expression'), ('sizeof', 'type'),
        ('_Alignof', 'type'), ('()', 'cast'), ('?:', 'conditional'), (',', 'sequence'),
        ('()', 'group'), ('(type){...}', 'compound_literal'), ('_Generic', 'generic_selection'),
        ('#', 'stringize'), ('##', 'token_paste'), ('defined', 'identifier'),
        ('defined', 'parenthesized_identifier'), ('_Pragma', 'pragma')}
    expected.update((x, 'binary') for x in ('*', '/', '%', '+', '-', '<<', '>>',
        '<', '<=', '>', '>=', '==', '!=', '&', '^', '|', '&&', '||'))
    expected.update((x, 'assignment') for x in ('=', '*=', '/=', '%=', '+=', '-=',
        '<<=', '>>=', '&=', '^=', '|='))
    check('Полный независимый перечень форм', (57, True),
          lambda: (static.size, {op.key for op in static.records()} == expected))
    check('initialize = неизменяемый каталог', True,
          lambda: static.records() == sorted(CATALOGUE, key=lambda op: op.key))
    check('Дубли отсутствуют', 57, lambda: len({op.key for op in CATALOGUE}))
    check('Разные формы *', (1, 2), lambda: (table.get('*', 'indirection', 'arity'), table.get('*', 'binary', 'arity')))
    check('Разные формы &', (1, 2), lambda: (table.get('&', 'address', 'arity'), table.get('&', 'binary', 'arity')))
    check('Разные формы + и -', (1, 2, 1, 2), lambda: tuple(table.get(x, f, 'arity') for x in ('+', '-') for f in ('unary', 'binary')))
    check('Prefix/postfix приоритет', (2, 1), lambda: (table.get('++', 'prefix', 'precedence'), table.get('++', 'postfix', 'precedence')))
    check('Скобки: call/cast/group', (-1, 2, 1), lambda: tuple(table.get('()', f, 'arity') for f in ('call', 'cast', 'group')))
    check('Сдвиг не использует UAC результата', 'Тип продвинутого левого операнда.', lambda: table.get('<<', 'binary', 'result'))
    check('Отсутствующая запись find', None, lambda: table.find('???', 'binary'))
    check('Отсутствующая запись get', 'KeyError', lambda: table.get('???', 'binary', 'arity'))
    check('Отсутствующая запись set', 'KeyError', lambda: table.set('???', 'binary', 'precedence', 5))
    check('Отсутствующая запись delete', 'KeyError', lambda: table.delete('???', 'binary'))
    check('Пустой ключ', 'ValueError', lambda: table.find('', 'binary'))
    check('Ключ из пробелов', 'ValueError', lambda: table.find('x', '  '))
    check('Неизвестный атрибут get', 'ValueError', lambda: table.get('+', 'binary', 'color'))
    check('Неизвестный атрибут set', 'ValueError', lambda: table.set('+', 'binary', 'color', 'red'))
    check('Дубликат add', 'ValueError', lambda: table.add(table.require('+', 'binary')))
    check('Неверный приоритет', 'ValueError', lambda: table.set('+', 'binary', 'precedence', 99))
    check('Тип bool не является целым приоритетом API', 'ValueError', lambda: table.set('+', 'binary', 'precedence', True))
    check('Неверная ассоциативность', 'ValueError', lambda: table.set('+', 'binary', 'associativity', 'X'))
    check('Неверная арность', 'ValueError', lambda: table.set('+', 'binary', 'arity', 7))
    check('Арность не соответствует обработчику', 'ValueError', lambda: table.set('+', 'binary', 'arity', 1))
    check('Несуществующий обработчик', 'ValueError', lambda: table.set('+', 'binary', 'handler', 'missing'))
    check('Пустой атрибут', 'ValueError', lambda: table.set('+', 'binary', 'result', ''))
    check('Изменение ключа запрещено', 'ValueError', lambda: table.set('+', 'binary', 'lexeme', '@'))
    check('Неуспешный set атомарен', 4, lambda: table.get('+', 'binary', 'precedence'))
    check('Статическая запись set защищена', 'PermissionError', lambda: static.set('+', 'binary', 'precedence', 5))
    check('Статическая таблица add защищена', 'PermissionError', lambda: static.add(table.require('+', 'binary')))
    check('Статическая таблица delete защищена', 'PermissionError', lambda: static.delete('+', 'binary'))
    check('Статическая таблица rehash защищена', 'PermissionError', lambda: static.reorganize())
    custom = replace(table.require('+', 'binary'), lexeme='@', form='teaching')
    check('Добавить новую запись', (58, True), lambda: (table.add(custom), table.size, table.find('@', 'teaching') == custom)[1:])
    check('Читать атрибут новой записи', 'emit_binary', lambda: table.get('@', 'teaching', 'handler'))
    check('Изменить допустимый атрибут копии', 5, lambda: (table.set('@', 'teaching', 'precedence', 5), table.get('@', 'teaching', 'precedence'))[1])
    check('Изменение копии не изменило стандарт', (4, 57), lambda: (static.get('+', 'binary', 'precedence'), len(CATALOGUE)))
    before = table.records()
    old_ids = {op.key: id(op) for op in before}
    check('Реорганизация изменяет число корзин', (64, 128), lambda: table.reorganize())
    check('Все атрибуты сохранены после rehash', True, lambda: table.records() == before)
    check('Все ссылки и поиск сохранены', True, lambda: all(id(table.require(*key)) == ident for key, ident in old_ids.items()))
    check('Все обработчики разрешаются после rehash', True, lambda: all(op.handler in HANDLERS for op in table.records()))
    check('Нулевая capacity запрещена', 'ValueError', lambda: table.reorganize(0))
    check('Одинаковая capacity запрещена', 'ValueError', lambda: table.reorganize(128))
    check('Коллизии: все записи в одной цепочке', (128, 1), lambda: table.reorganize(1))
    check('Коллизии: поиск всех записей', True, lambda: all(table.find(*op.key) == op for op in before))
    check('Удаление из цепочки', (57, None), lambda: (table.delete('@', 'teaching'), table.size, table.find('@', 'teaching'))[1:])
    check('Соседние записи цепочки сохранены', True, lambda: all(table.find(*op.key) == op for op in CATALOGUE))
    empty = OperationTable(1, editable=True)
    check('Пустая таблица: поиск', None, lambda: empty.find('+', 'binary'))
    check('Пустая таблица: delete', 'KeyError', lambda: empty.delete('+', 'binary'))
    check('Пустая таблица: rehash', ((1, 2), 0), lambda: (empty.reorganize(), empty.size))
    check('Диспетчеризация сложения', 'BINARY[+](a, b)', lambda: static.dispatch('+', 'binary', 'a', 'b'))
    check('Короткое замыкание в описании IR', 'SHORT_CIRCUIT[&&](first=a, deferred=b)', lambda: static.dispatch('&&', 'binary', 'a', 'b'))
    check('Вариативный вызов без аргументов C', 'CALL(f; args=[])', lambda: static.dispatch('()', 'call', 'f'))
    check('Вызов: недостаточно операндов', 'ValueError', lambda: static.dispatch('()', 'call'))
    check('Условная операция: ровно 3', 'ValueError', lambda: static.dispatch('?:', 'conditional', 'a', 'b'))
    check('Пустой символический операнд', 'ValueError', lambda: static.dispatch('+', 'unary', ' '))
    check('_Generic: нет списка ассоциаций', 'ValueError', lambda: static.dispatch('_Generic', 'generic_selection', 'x'))
    with tempfile.TemporaryDirectory(prefix='test-', dir=HERE) as temp:
        db = Path(temp) / 'table.json'
        table.save(db)
        restored = OperationTable.load(db, editable=True)
        check('JSON round-trip сохраняет записи/корзины', (True, 1), lambda: (restored.records() == table.records(), len(restored.buckets)))
        cli = [sys.executable, str(HERE / 'operations.py'), '--db', str(db)]
        proc = subprocess.run([*cli, 'get', '*', 'binary', 'arity'], capture_output=True, text=True)
        check('Реальный CLI get', (0, '2'), lambda: (proc.returncode, proc.stdout.strip()))
        proc = subprocess.run([*cli, 'delete', '+', 'binary'], capture_output=True, text=True)
        check('Реальный CLI защищает стандарт', (2, True), lambda: (proc.returncode, 'Статическая' in proc.stderr))
        proc = subprocess.run([*cli, '--editable', 'set', '+', 'binary', 'precedence', '5'], capture_output=True, text=True)
        check('Реальный CLI сохраняет мутацию', (0, 5), lambda: (proc.returncode, OperationTable.load(db, editable=True).get('+', 'binary', 'precedence')))
        check('Измененный JSON запрещен стандартному режиму', 'ValueError', lambda: OperationTable.load(db))
        proc = subprocess.run([*cli, '--editable', 'menu'], input='get + binary precedence\nreorganize 16\nget + binary precedence\nquit\n', capture_output=True, text=True)
        check('Меню и поиск после реорганизации', (0, True, True), lambda: (proc.returncode, 'REHASH 1 -> 16' in proc.stdout, proc.stdout.count('\n5\n') == 2))

        # Regression: valid JSON can still have an invalid table schema.
        # Removing root/schema validation must fail these real file/CLI checks.
        for label, value in [('null', None), ('list', [])]:
            malformed = Path(temp) / f'{label}.json'
            malformed.write_text(json.dumps(value), encoding='utf-8')
            proc = subprocess.run([sys.executable, str(HERE / 'operations.py'),
                '--db', str(malformed), '--editable', 'get', '+', 'binary', 'precedence'],
                capture_output=True, text=True)
            check(f'CLI: корень JSON {label} — ERROR без traceback', (2, True, False),
                lambda: (proc.returncode, proc.stderr.startswith('ERROR:'), 'Traceback' in proc.stderr))
        for label, value in [
            ('records не массив', {'standard': 'C11', 'capacity': 64, 'records': 'bad'}),
            ('запись не объект', {'standard': 'C11', 'capacity': 64, 'records': [[]]}),
            ('нет capacity', {'standard': 'C11', 'records': []})]:
            malformed = Path(temp) / 'schema.json'
            malformed.write_text(json.dumps(value), encoding='utf-8')
            check(f'load: {label} — ValueError', 'ValueError',
                lambda: OperationTable.load(malformed, editable=True))
        malformed = Path(temp) / 'syntax.json'
        malformed.write_text('{broken', encoding='utf-8')
        proc = subprocess.run([sys.executable, str(HERE / 'operations.py'), '--db', str(malformed),
            '--editable', 'list'], capture_output=True, text=True)
        check('CLI: синтаксически неверный JSON — ERROR без traceback', (2, True, False),
            lambda: (proc.returncode, proc.stderr.startswith('ERROR:'), 'Traceback' in proc.stderr))

        # A directory at the actual .tmp path forces a real save failure even
        # when tests run with permission to write the containing directory.
        blocked = Path(temp) / 'blocked.json'
        OperationTable.initialize().save(blocked)
        blocked.with_suffix('.json.tmp').mkdir()
        blocked_cli = [sys.executable, str(HERE / 'operations.py'), '--db', str(blocked), '--editable']
        proc = subprocess.run([*blocked_cli, 'menu'],
            input='set + binary precedence 5\nget + binary precedence\nquit\n',
            capture_output=True, text=True)
        check('Меню: ошибка save сообщает о памяти и продолжает ввод', (0, True, True),
            lambda: (proc.returncode, 'ERROR:' in proc.stdout and 'не сохранено' in proc.stdout,
                     '\n5\n' in proc.stdout))
        check('Меню: нет UPDATED при ошибке save', False, lambda: 'UPDATED' in proc.stdout)
        check('Меню: ошибка save сохраняет прежний файл', 4,
            lambda: OperationTable.load(blocked).get('+', 'binary', 'precedence'))
        proc = subprocess.run([*blocked_cli, 'set', '+', 'binary', 'precedence', '5'],
            capture_output=True, text=True)
        check('CLI: ошибка save — exit 2 без подтверждения успеха', (2, False, True),
            lambda: (proc.returncode, 'UPDATED' in proc.stdout, proc.stderr.startswith('ERROR:')))
        check('CLI: ошибка save сохраняет прежний файл', 4,
            lambda: OperationTable.load(blocked).get('+', 'binary', 'precedence'))
    failed = sum(not row[3] for row in RESULTS)
    print(f'\nTOTAL={len(RESULTS)} PASS={len(RESULTS)-failed} FAIL={failed}')
    return int(bool(failed))


if __name__ == '__main__':
    raise SystemExit(run())
