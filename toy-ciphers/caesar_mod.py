"""Модифицированный шифр Цезаря (ЛР №2, вариант 4).

Классический шифр Цезаря сдвигает каждый символ на фиксированную величину k.
Модификация устраняет уязвимость к частотному анализу и простому перебору:
  - преобразование выполняется над полным байтовым алфавитом Z_256
    (поддержка кириллицы UTF-8, латиницы, цифр, знаков препинания и любых файлов);
  - для каждого байта на позиции i вычисляется динамический сдвиг, зависящий
    от базового смещения base_shift, ключевой фразы key и позиции i:
        shift_i = (base_shift + key[i mod |key|] + (i * 7 + 3)) mod 256
        E(b_i)  = (b_i + shift_i) mod 256
        D(c_i)  = (c_i - shift_i) mod 256
"""

from __future__ import annotations

DEFAULT_BASE_SHIFT = 11


def _compute_shift(index: int, key_bytes: bytes, base_shift: int) -> int:
    return (base_shift + key_bytes[index % len(key_bytes)] + (index * 7 + 3)) % 256


def caesar_encrypt(data: bytes, key: str | bytes, base_shift: int = DEFAULT_BASE_SHIFT) -> bytes:
    """Шифрует поток байтов модифицированным позиционно-ключевым шифром Цезаря."""
    key_bytes = key.encode("utf-8") if isinstance(key, str) else bytes(key)
    if not key_bytes:
        raise ValueError("Ключ для модифицированного шифра Цезаря не может быть пустым.")
    out = bytearray(len(data))
    for i, b in enumerate(data):
        shift = _compute_shift(i, key_bytes, base_shift)
        out[i] = (b + shift) % 256
    return bytes(out)


def caesar_decrypt(data: bytes, key: str | bytes, base_shift: int = DEFAULT_BASE_SHIFT) -> bytes:
    """Расшифровывает поток байтов, зашифрованный модифицированным шифром Цезаря."""
    key_bytes = key.encode("utf-8") if isinstance(key, str) else bytes(key)
    if not key_bytes:
        raise ValueError("Ключ для модифицированного шифра Цезаря не может быть пустым.")
    out = bytearray(len(data))
    for i, b in enumerate(data):
        shift = _compute_shift(i, key_bytes, base_shift)
        out[i] = (b - shift) % 256
    return bytes(out)
