"""Симметричный блочный шифр «Сеть Фейстеля», схема рис. 2.13(в) — type 3 (ЛР №2, вариант 4).

Параметры по заданию:
  - Длина блока данных: 128 бит (16 байт).
  - Длина одного потока (ветви): 32 бита (4 байта), всего 4 потока (X1, X2, X3, X4).
  - Количество раундов: >= 8 (по умолчанию 8).
  - Образующая функция F: XOR ветви X1 с 32-битным раундовым подключом.
  - Минимальный размер исходного ключа: >= 128 бит (16 байт).

Один раунд прямого преобразования (рис. 2.13(в), type 3):
    Y1 = X1
    Y2 = X2 ^ F(X1, K_{r,1})
    Y3 = X3 ^ F(X1, K_{r,2})
    Y4 = X4 ^ F(X1, K_{r,3})
    (X1', X2', X3', X4') = (Y2, Y3, Y4, Y1)   # циклический сдвиг влево

Один раунд обратного преобразования (расшифрование, r = R-1 .. 0):
    (Y1, Y2, Y3, Y4) = (X4', X1', X2', X3')   # обратный циклический сдвиг вправо
    X1 = Y1
    X2 = Y2 ^ F(Y1, K_{r,1})
    X3 = Y3 ^ F(Y1, K_{r,2})
    X4 = Y4 ^ F(Y1, K_{r,3})
"""

from __future__ import annotations

import hashlib
import struct
from typing import List, Tuple

BLOCK_BITS = 128
BRANCH_BITS = 32
BLOCK_BYTES = BLOCK_BITS // 8       # 16 байт
BRANCH_BYTES = BRANCH_BITS // 8     # 4 байта
MIN_KEY_BYTES = BLOCK_BYTES         # >= 128 бит (16 байт)
MIN_ROUNDS = 8
DEFAULT_ROUNDS = 8

BLOCK_STRUCT = struct.Struct(">4I")  # 4 потока по 32 бита (unsigned int, big-endian)


def pkcs7_pad(data: bytes, block_size: int = BLOCK_BYTES) -> bytes:
    """Дополняет данные по стандарту PKCS#7 до кратности block_size (16 байт)."""
    pad_len = block_size - (len(data) % block_size)
    return data + bytes([pad_len] * pad_len)


def pkcs7_unpad(data: bytes, block_size: int = BLOCK_BYTES) -> bytes:
    """Удаляет и проверяет дополнение PKCS#7."""
    if not data or len(data) % block_size != 0:
        raise ValueError("Некорректная длина зашифрованных данных (не кратна 16 байтам).")
    pad_len = data[-1]
    if pad_len < 1 or pad_len > block_size:
        raise ValueError(f"Некорректный байт дополнения PKCS#7: {pad_len}.")
    if data[-pad_len:] != bytes([pad_len] * pad_len):
        raise ValueError("Нарушена структура дополнения PKCS#7 (возможен неверный ключ).")
    return data[:-pad_len]


def feistel_f(branch_x1: int, subkey: int) -> int:
    """Образующая функция F: побитовое исключающее ИЛИ (XOR) 32-битного потока с ключом."""
    return (branch_x1 ^ subkey) & 0xFFFFFFFF


def derive_round_keys(key: bytes, rounds: int = DEFAULT_ROUNDS) -> List[Tuple[int, int, int]]:
    """Формирует расписание раундовых подключей из ключа длиной >= 128 бит.

    Для каждого раунда r генерируются три 32-битных подключа (K_{r,1}, K_{r,2}, K_{r,3})
    для ветвей X2, X3, X4 с помощью криптографической хеш-функции SHA-256.
    """
    if len(key) < MIN_KEY_BYTES:
        raise ValueError(
            f"Размер ключа должен быть не менее {BLOCK_BITS} бит ({MIN_KEY_BYTES} байт), "
            f"получено {len(key) * 8} бит ({len(key)} байт)."
        )
    if rounds < MIN_ROUNDS:
        raise ValueError(f"Количество раундов должно быть не менее {MIN_ROUNDS}.")

    schedule: List[Tuple[int, int, int]] = []
    for r in range(rounds):
        digest = hashlib.sha256(key + struct.pack(">I", r)).digest()
        k1, k2, k3 = struct.unpack(">3I", digest[:12])
        schedule.append((k1, k2, k3))
    return schedule


def encrypt_block_type3(block: bytes, round_keys: List[Tuple[int, int, int]]) -> bytes:
    """Шифрует один 128-битный блок по схеме Сети Фейстеля рис. 2.13(в) (type 3)."""
    x1, x2, x3, x4 = BLOCK_STRUCT.unpack(block)
    for k1, k2, k3 in round_keys:
        y1 = x1
        y2 = x2 ^ feistel_f(x1, k1)
        y3 = x3 ^ feistel_f(x1, k2)
        y4 = x4 ^ feistel_f(x1, k3)
        # Циклический сдвиг потоков влево: X1 -> Z4, X2 -> Z1, X3 -> Z2, X4 -> Z3
        x1, x2, x3, x4 = y2, y3, y4, y1
    return BLOCK_STRUCT.pack(x1, x2, x3, x4)


def decrypt_block_type3(block: bytes, round_keys: List[Tuple[int, int, int]]) -> bytes:
    """Расшифровывает один 128-битный блок по обратной схеме Сети Фейстеля type 3."""
    x1, x2, x3, x4 = BLOCK_STRUCT.unpack(block)
    for k1, k2, k3 in reversed(round_keys):
        # Обратный циклический сдвиг вправо: восстанавливаем Y1 = исходное X1 раунда
        y1, y2, y3, y4 = x4, x1, x2, x3
        x1 = y1
        x2 = y2 ^ feistel_f(y1, k1)
        x3 = y3 ^ feistel_f(y1, k2)
        x4 = y4 ^ feistel_f(y1, k3)
    return BLOCK_STRUCT.pack(x1, x2, x3, x4)


def feistel_encrypt(data: bytes, key: str | bytes, rounds: int = DEFAULT_ROUNDS) -> bytes:
    """Шифрует произвольный массив байтов с помощью Сети Фейстеля (type 3)."""
    key_bytes = key.encode("utf-8") if isinstance(key, str) else bytes(key)
    round_keys = derive_round_keys(key_bytes, rounds=rounds)
    padded = pkcs7_pad(data, BLOCK_BYTES)
    out = bytearray()
    for offset in range(0, len(padded), BLOCK_BYTES):
        out.extend(encrypt_block_type3(padded[offset : offset + BLOCK_BYTES], round_keys))
    return bytes(out)


def feistel_decrypt(data: bytes, key: str | bytes, rounds: int = DEFAULT_ROUNDS) -> bytes:
    """Расшифровывает массив байтов, зашифрованный Сетью Фейстеля (type 3)."""
    if not data or len(data) % BLOCK_BYTES != 0:
        raise ValueError("Длина шифротекста должна быть кратна размеру блока (16 байт).")
    key_bytes = key.encode("utf-8") if isinstance(key, str) else bytes(key)
    round_keys = derive_round_keys(key_bytes, rounds=rounds)
    out = bytearray()
    for offset in range(0, len(data), BLOCK_BYTES):
        out.extend(decrypt_block_type3(data[offset : offset + BLOCK_BYTES], round_keys))
    return pkcs7_unpad(bytes(out), BLOCK_BYTES)
