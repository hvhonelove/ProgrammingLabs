"""Программа двухэтапного шифрования файлов (ЛР №2, вариант 4).

Этапы прямого преобразования:
  1. Базовый алгоритм: модифицированный позиционно-ключевой шифр Цезаря.
  2. Симметричный блочный алгоритм: Сеть Фейстеля по схеме рис. 2.13(в) (type 3),
     блок 128 бит (4 потока по 32 бита), 8 раундов, F(X1, K) = X1 XOR K, |K| >= 128 бит.

Функции программы:
  - чтение и просмотр исходного файла;
  - двухэтапное шифрование с сохранением промежуточного и итогового файлов;
  - просмотр зашифрованных данных (текстовый и шестнадцатеричный формат);
  - двухэтапное расшифрование и просмотр восстановленного документа;
  - проверка целостности (SHA-256) исходного и расшифрованного файлов.
"""

from __future__ import annotations

import argparse
import hashlib
import sys
from pathlib import Path
from typing import Optional

from caesar_mod import DEFAULT_BASE_SHIFT, caesar_decrypt, caesar_encrypt
from feistel_type3 import BLOCK_BITS, BLOCK_BYTES, BRANCH_BITS, DEFAULT_ROUNDS, feistel_decrypt, feistel_encrypt

BASE_DIR = Path(__file__).resolve().parent
DATA_DIR = BASE_DIR / "data"


def sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def format_printable_preview(data: bytes, max_chars: int = 160) -> str:
    """Безопасное отображение произвольных байтов в консоли (печатные ASCII + '.' для непечатных)."""
    chars = [chr(b) if 32 <= b <= 126 else "." for b in data[:max_chars]]
    suffix = " ..." if len(data) > max_chars else ""
    return "".join(chars) + suffix


def format_hex_preview(data: bytes, max_bytes: int = 48) -> str:
    head = " ".join(f"{b:02X}" for b in data[:max_bytes])
    return head + (" ..." if len(data) > max_bytes else "")


class CipherPipeline:
    """Конвейер чтения, шифрования, расшифрования и просмотра файлов."""

    def __init__(
        self,
        data_dir: Path = DATA_DIR,
        rounds: int = DEFAULT_ROUNDS,
        base_shift: int = DEFAULT_BASE_SHIFT,
    ) -> None:
        self.data_dir = Path(data_dir)
        self.rounds = rounds
        self.base_shift = base_shift

        self.input_path = self.data_dir / "input.txt"
        self.caesar_key_path = self.data_dir / "caesar_key.txt"
        self.feistel_key_path = self.data_dir / "feistel_key.txt"

        self.caesar_enc_path = self.data_dir / "caesar_enc.bin"
        self.feistel_enc_path = self.data_dir / "feistel_enc.bin"
        self.feistel_dec_path = self.data_dir / "feistel_dec.bin"
        self.decrypted_path = self.data_dir / "decrypted.txt"

    def _read_key(self, path: Path) -> bytes:
        return path.read_text(encoding="utf-8").strip().encode("utf-8")

    def view_original(self) -> str:
        raw = self.input_path.read_bytes()
        text = raw.decode("utf-8", errors="replace")
        return (
            f"--- Исходный документ ({self.input_path.name}, {len(raw)} байт) ---\n"
            f"{text}\n"
            f"SHA-256: {sha256_hex(raw)}"
        )

    def encrypt_file(self) -> str:
        plain = self.input_path.read_bytes()
        c_key = self._read_key(self.caesar_key_path)
        f_key = self._read_key(self.feistel_key_path)

        # Этап 1: модифицированный шифр Цезаря
        caesar_ct = caesar_encrypt(plain, c_key, base_shift=self.base_shift)
        self.caesar_enc_path.write_bytes(caesar_ct)

        # Этап 2: Сеть Фейстеля рис. 2.13(в) (type 3)
        feistel_ct = feistel_encrypt(caesar_ct, f_key, rounds=self.rounds)
        self.feistel_enc_path.write_bytes(feistel_ct)

        blocks_count = len(feistel_ct) // BLOCK_BYTES
        return (
            "Шифрование выполнено успешно.\n"
            f"  [1] Модифицированный шифр Цезаря -> {self.caesar_enc_path.name} ({len(caesar_ct)} байт)\n"
            f"      Ключ Цезаря: '{c_key.decode('utf-8')}', базовый сдвиг: {self.base_shift}\n"
            f"  [2] Сеть Фейстеля type 3 (блок {BLOCK_BITS} бит, поток {BRANCH_BITS} бит, "
            f"{self.rounds} раундов, ключ {len(f_key) * 8} бит)\n"
            f"      -> {self.feistel_enc_path.name} ({len(feistel_ct)} байт, блоков: {blocks_count})"
        )

    def view_encrypted(self) -> str:
        lines: list[str] = []
        if self.caesar_enc_path.exists():
            c_bytes = self.caesar_enc_path.read_bytes()
            lines.append(f"--- Промежуточный шифротекст: Модифицированный Цезарь ({len(c_bytes)} байт) ---")
            lines.append(f"ASCII-вид : {format_printable_preview(c_bytes)}")
            lines.append(f"HEX-данные: {format_hex_preview(c_bytes)}")
        else:
            lines.append("Файл промежуточного шифротекста (caesar_enc.bin) ещё не создан.")

        if self.feistel_enc_path.exists():
            f_bytes = self.feistel_enc_path.read_bytes()
            lines.append(f"\n--- Итоговый шифротекст: Сеть Фейстеля type 3 ({len(f_bytes)} байт) ---")
            lines.append(f"ASCII-вид : {format_printable_preview(f_bytes)}")
            lines.append(f"HEX-данные: {format_hex_preview(f_bytes)}")
            lines.append(f"SHA-256   : {sha256_hex(f_bytes)}")
        else:
            lines.append("Файл шифротекста Сети Фейстеля (feistel_enc.bin) ещё не создан.")
        return "\n".join(lines)

    def decrypt_file(self) -> str:
        if not self.feistel_enc_path.exists():
            raise FileNotFoundError("Сначала выполните шифрование файла.")
        c_key = self._read_key(self.caesar_key_path)
        f_key = self._read_key(self.feistel_key_path)

        feistel_ct = self.feistel_enc_path.read_bytes()
        # Обратный этап 1: расшифрование Сети Фейстеля type 3
        after_feistel = feistel_decrypt(feistel_ct, f_key, rounds=self.rounds)
        self.feistel_dec_path.write_bytes(after_feistel)

        # Обратный этап 2: обратный модифицированный шифр Цезаря
        restored = caesar_decrypt(after_feistel, c_key, base_shift=self.base_shift)
        self.decrypted_path.write_bytes(restored)

        return (
            "Расшифрование выполнено успешно.\n"
            f"  [1] Обратная Сеть Фейстеля type 3 -> {self.feistel_dec_path.name} ({len(after_feistel)} байт)\n"
            f"  [2] Обратный модифицированный Цезарь -> {self.decrypted_path.name} ({len(restored)} байт)"
        )

    def view_decrypted(self) -> str:
        if not self.decrypted_path.exists():
            return "Расшифрованный документ ещё не создан."
        dec_raw = self.decrypted_path.read_bytes()
        orig_raw = self.input_path.read_bytes()
        dec_text = dec_raw.decode("utf-8", errors="replace")
        match = (dec_raw == orig_raw)
        verdict = "СОВПАДАЕТ (100% восстановление)" if match else "НЕ СОВПАДАЕТ"
        return (
            f"--- Расшифрованный документ ({self.decrypted_path.name}, {len(dec_raw)} байт) ---\n"
            f"{dec_text}\n"
            f"SHA-256 расшифрованного: {sha256_hex(dec_raw)}\n"
            f"Сверка с исходным файлом: {verdict}"
        )


def run_demo(pipeline: CipherPipeline) -> str:
    sections = [
        "=== ЛР №2 (Вариант 4): Модифицированный шифр Цезаря + Сеть Фейстеля рис. 2.13(в) ===",
        pipeline.view_original(),
        pipeline.encrypt_file(),
        pipeline.view_encrypted(),
        pipeline.decrypt_file(),
        pipeline.view_decrypted(),
    ]
    return "\n\n".join(sections)


def run_interactive(pipeline: CipherPipeline) -> int:
    print("=== ЛР №2 (Вариант 4): Модифицированный шифр Цезаря + Сеть Фейстеля type 3 ===")
    menu = (
        "\nВыберите действие:\n"
        "  1. Просмотреть исходный файл\n"
        "  2. Зашифровать файл (Модифицированный Цезарь -> Сеть Фейстеля type 3)\n"
        "  3. Просмотреть зашифрованные файлы\n"
        "  4. Расшифровать файл (Сеть Фейстеля type 3 -> Модифицированный Цезарь)\n"
        "  5. Просмотреть расшифрованный документ и сверить целостность\n"
        "  6. Выполнить полный цикл демонстрации\n"
        "  0. Выход"
    )
    while True:
        print(menu)
        try:
            choice = input("Ваш выбор: ").strip()
        except EOFError:
            break
        if choice == "0":
            print("Выход из программы.")
            break
        try:
            if choice == "1":
                print("\n" + pipeline.view_original())
            elif choice == "2":
                print("\n" + pipeline.encrypt_file())
            elif choice == "3":
                print("\n" + pipeline.view_encrypted())
            elif choice == "4":
                print("\n" + pipeline.decrypt_file())
            elif choice == "5":
                print("\n" + pipeline.view_decrypted())
            elif choice == "6":
                print("\n" + run_demo(pipeline))
            else:
                print("Неверный пункт меню.")
        except Exception as exc:
            print(f"Ошибка: {exc}")
    return 0


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="ЛР №2 (Вариант 4): Цезарь + Сеть Фейстеля type 3")
    parser.add_argument("--data-dir", type=Path, default=DATA_DIR, help="Каталог с файлами данных и ключей")
    parser.add_argument("--rounds", type=int, default=DEFAULT_ROUNDS, help="Число раундов Сети Фейстеля (>= 8)")
    parser.add_argument("--demo", action="store_true", help="Выполнить полный автоматический прогон")
    args = parser.parse_args(argv)

    pipeline = CipherPipeline(data_dir=args.data_dir, rounds=args.rounds)
    if args.demo:
        print(run_demo(pipeline))
        return 0
    return run_interactive(pipeline)


if __name__ == "__main__":
    sys.exit(main())
