"""Unit tests for LZ77 and LZW compression implementations."""

from __future__ import annotations

import random
import unittest

import lz77
import lzw


class TestCompressionAlgorithms(unittest.TestCase):
    SAMPLE_INPUTS = [
        ("empty", b""),
        ("single_byte", b"A"),
        ("two_bytes", b"AB"),
        ("all_same_run", b"A" * 500),
        ("kwkwk_case", b"ABABABA"),
        ("kwkwk_long", b"ABABABABABABABABABABABA"),
        ("classic_tobe", b"TOBEORNOTTOBEORTOBEORNOT"),
        ("utf8_unicode", "Data compression: naïve résumé — 日本語 🚀".encode("utf-8")),
        ("all_byte_values", bytes(range(256))),
        ("all_byte_values_repeated", bytes(range(256)) * 5),
        (
            "english_prose",
            (
                b"The quick brown fox jumps over the lazy dog. "
                b"The quick brown fox jumps again over the same lazy dog."
            ),
        ),
    ]

    def test_lz77_round_trip(self) -> None:
        for name, data in self.SAMPLE_INPUTS:
            with self.subTest(case=name):
                compressed = lz77.compress(data)
                decompressed = lz77.decompress(compressed)
                self.assertEqual(decompressed, data)

    def test_lzw_round_trip(self) -> None:
        for name, data in self.SAMPLE_INPUTS:
            with self.subTest(case=name):
                compressed = lzw.compress(data)
                decompressed = lzw.decompress(compressed)
                self.assertEqual(decompressed, data)

    def test_lz77_overlapping_match(self) -> None:
        data = b"XYZ" + b"ABC" * 100
        tokens = lz77.compress_to_tokens(data)
        self.assertTrue(any(t.length > t.offset for t in tokens if t.offset > 0))
        self.assertEqual(lz77.decompress(lz77.compress(data)), data)

    def test_lz77_match_ending_at_eof(self) -> None:
        data = b"ABCDEFGHABCDEFGH"
        tokens = lz77.compress_to_tokens(data)
        self.assertIsNone(tokens[-1].next_byte)
        self.assertEqual(lz77.decompress(lz77.compress(data)), data)

    def test_lzw_kwkwk_special_case_triggered(self) -> None:
        # "ABABABA" generates codes [65, 66, 256, 258] where 258 hits code == next_code.
        data = b"ABABABA"
        codes = lzw.compress_to_codes(data)
        self.assertEqual(codes, [65, 66, 256, 258])
        self.assertEqual(lzw.decompress_from_codes(codes), data)

    def test_lzw_dictionary_saturation(self) -> None:
        # With max_bits=9 (512 entries), dictionary fills quickly and must stay lossless.
        rng = random.Random(123)
        data = (b"PATTERN_" + rng.randbytes(20)) * 80
        compressed = lzw.compress(data, max_bits=9)
        self.assertEqual(lzw.decompress(compressed), data)

    def test_random_binary_round_trip(self) -> None:
        rng = random.Random(99)
        data = rng.randbytes(4096)
        self.assertEqual(lz77.decompress(lz77.compress(data)), data)
        self.assertEqual(lzw.decompress(lzw.compress(data)), data)

    def test_compression_actually_shrinks_repetitive_data(self) -> None:
        data = b"ABCD" * 250  # 1000 bytes
        self.assertLess(len(lz77.compress(data)), len(data))
        self.assertLess(len(lzw.compress(data)), len(data))

    def test_invalid_parameters_and_corrupted_streams(self) -> None:
        with self.assertRaises(ValueError):
            lz77.compress(b"abc", window_size=0)
        with self.assertRaises(ValueError):
            lz77.compress(b"abc", lookahead_size=16)
        with self.assertRaises(ValueError):
            lz77.decompress(b"12")
        with self.assertRaises(ValueError):
            lzw.compress(b"abc", max_bits=8)
        with self.assertRaises(ValueError):
            lzw.decompress(b"\x07\x00")


if __name__ == "__main__":
    unittest.main()
