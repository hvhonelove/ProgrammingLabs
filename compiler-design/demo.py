#!/usr/bin/env python3
"""Reproducible table manipulation demo, with expected and actual outcomes."""
from dataclasses import replace
from operations import OperationTable


def show(command, expected, action):
    print(f'\n> {command}\nОжидается: {expected}')
    try:
        print(f'Фактически: {action()}')
    except (ValueError, KeyError, PermissionError) as error:
        print(f'Фактически: {type(error).__name__}: {error}')


standard = OperationTable.initialize()
table = standard.teaching_copy()
show('initialize', 'C11, 57 записей', lambda: f'C11, {standard.size} записей')
show("get '*' indirection arity; get '*' binary arity", '(1, 2)',
     lambda: (table.get('*', 'indirection', 'arity'), table.get('*', 'binary', 'arity')))
show("find '?' absent", 'None', lambda: table.find('?', 'absent'))
show("dispatch '+' binary a b", 'BINARY[+](a, b)', lambda: table.dispatch('+', 'binary', 'a', 'b'))
show("dispatch '?:' conditional cond left right", 'BRANCH(cond=cond, then=left, else=right)',
     lambda: table.dispatch('?:', 'conditional', 'cond', 'left', 'right'))
show("set '+' binary precedence 5 (стандарт)", 'PermissionError',
     lambda: standard.set('+', 'binary', 'precedence', 5))
custom = replace(table.require('+', 'binary'), lexeme='@', form='teaching')
show('add @/teaching', '58 записей', lambda: (table.add(custom), f'{table.size} записей')[1])
show('add @/teaching повторно', 'ValueError: повтор ключа', lambda: table.add(custom))
show('set @ teaching precedence 5; get', '5',
     lambda: (table.set('@', 'teaching', 'precedence', 5), table.get('@', 'teaching', 'precedence'))[1])
show('set @ teaching color red', 'ValueError: неизвестный атрибут',
     lambda: table.set('@', 'teaching', 'color', 'red'))
before = table.records()
links = {op.key: op.handler for op in before}
show('reorganize', '(64, 128)', lambda: table.reorganize())
show('проверить записи и связи после rehash', '(True, True)',
     lambda: (table.records() == before,
              all(table.require(*key).handler == handler for key, handler in links.items())))
show('find @ teaching после rehash', '5', lambda: table.get('@', 'teaching', 'precedence'))
show('delete @ teaching', '57 записей; поиск None',
     lambda: (table.delete('@', 'teaching'), f'{table.size} записей; поиск {table.find("@", "teaching")}')[1])
show('initialize независимого стандартного экземпляра', 'True',
     lambda: table.records() == OperationTable.initialize().records())
