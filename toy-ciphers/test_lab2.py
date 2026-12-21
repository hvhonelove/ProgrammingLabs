"""Модульные тесты для ЛР №2 (модифицированный шифр Цезаря + Сеть Фейстеля type 3)."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from caesar_mod import caesar_decrypt, caesar_encrypt
from feistel_type3 import (
    BLOCK_BYTES,
    decrypt_block_type3,
    derive_round_keys,
    encrypt_block_type3,
    feistel_decrypt,
    feistel_encrypt,
)
from main import CipherPipeline


class TestLab2Crypto(unittest.TestCase):
    def test_caesar_roundtrip_and_polyalphabetic_property(self) -> None:
        key = "SecretKey4"
        samples = [
            b"",
            b"AAAAAAAAAA",
            "Привет, мир! Проверка кириллицы 1234567890.\nНовая строка.".encode("utf-8"),
            bytes(range(256)),
        ]
        for data in samples:
            enc = caesar_encrypt(data, key)
            dec = caesar_decrypt(enc, key)
            self.assertEqual(dec, data)

        # Одинаковые входные символы должны давать разные байты шифротекста
        same_enc = caesar_encrypt(b"AAAAAAAAAA", key)
        self.assertGreater(len(set(same_enc)), 5)

    def test_feistel_type3_single_block_invertibility(self) -> None:
        key = b"0123456789ABCDEF"  # ровно 128 бит
        rkeys = derive_round_keys(key, rounds=8)
        block = b"HelloFeistel128!"  # ровно 16 байт = 128 бит
        ct = encrypt_block_type3(block, rkeys)
        self.assertNotEqual(ct, block)
        self.assertEqual(len(ct), BLOCK_BYTES)
        pt = decrypt_block_type3(ct, rkeys)
        self.assertEqual(pt, block)

    def test_feistel_type3_arbitrary_lengths_and_padding(self) -> None:
        key = "FeistelType3_MasterKey_256bit_V4"
        for length in [0, 1, 7, 15, 16, 17, 31, 32, 100, 257]:
            # Включаем нулевые байты в конце, чтобы проверить корректность PKCS#7
            data = bytes((i * 19) % 256 for i in range(length))
            if length > 0:
                data = data[:-1] + b"\x00"
            ct = feistel_encrypt(data, key, rounds=8)
            self.assertEqual(len(ct) % BLOCK_BYTES, 0)
            pt = feistel_decrypt(ct, key, rounds=8)
            self.assertEqual(pt, data)

    def test_feistel_key_and_rounds_validation(self) -> None:
        with self.assertRaises(ValueError):
            feistel_encrypt(b"abc", b"short_key")  # < 128 бит
        with self.assertRaises(ValueError):
            feistel_encrypt(b"abc", b"0123456789ABCDEF", rounds=4)  # < 8 раундов

    def test_feistel_wrong_key_does_not_restore_plaintext(self) -> None:
        data = b"Confidential test message for DonNTU lab 2 variant 4"
        ct = feistel_encrypt(data, "KeyOne_128bit_Minimum_OK")
        try:
            wrong_pt = feistel_decrypt(ct, "KeyTwo_128bit_Minimum_OK")
            self.assertNotEqual(wrong_pt, data)
        except ValueError:
            # Ошибка проверки PKCS#7 при неверном ключе ожидаема
            pass

    def test_full_pipeline_end_to_end(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            dst_data = Path(tmp) / "data"
            dst_data.mkdir()
            (dst_data / "input.txt").write_text("Демонстрационное сообщение.\n", encoding="utf-8")
            from secrets import token_hex
            for name in ("caesar_key.txt", "feistel_key.txt"):
                (dst_data / name).write_text(token_hex(16), encoding="utf-8")
            pipe = CipherPipeline(data_dir=dst_data, rounds=8)
            pipe.encrypt_file()
            pipe.decrypt_file()
            self.assertEqual(pipe.input_path.read_bytes(), pipe.decrypted_path.read_bytes())
            self.assertEqual(pipe.caesar_enc_path.read_bytes(), pipe.feistel_dec_path.read_bytes())
            self.assertNotEqual(pipe.input_path.read_bytes(), pipe.caesar_enc_path.read_bytes())
            self.assertNotEqual(pipe.caesar_enc_path.read_bytes(), pipe.feistel_enc_path.read_bytes())


if __name__ == "__main__":
    unittest.main(verbosity=2)
