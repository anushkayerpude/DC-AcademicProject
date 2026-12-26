"""From-scratch LZ77 sliding-window compression and decompression.

Each token is the classic textbook triplet: (offset, length, next_byte)
  - offset:    distance back into the search buffer (0..4095, 12 bits)
  - length:    number of matched bytes (0..15, 4 bits)
  - next_byte: the first unmatched byte after the match (0..255, 8 bits),
               or None if the match reaches the exact end of input.

Binary format:
  - 4-byte big-endian unsigned integer: original data length in bytes
  - Sequence of 3-byte tokens:
      bytes 0..1: (offset << 4) | length   (12-bit offset + 4-bit length)
      byte  2:    next_byte (0 if None / EOF)
"""

from __future__ import annotations

import struct
from dataclasses import dataclass

DEFAULT_WINDOW_SIZE = 4095   # 2^12 - 1 (fits in 12 bits)
DEFAULT_LOOKAHEAD_SIZE = 15  # 2^4 - 1  (fits in 4 bits)


@dataclass(frozen=True)
class LZ77Token:
    offset: int
    length: int
    next_byte: int | None

    def format_readable(self) -> str:
        if self.next_byte is None:
            char = "EOF"
        elif 32 <= self.next_byte <= 126:
            char = repr(chr(self.next_byte))
        else:
            char = f"0x{self.next_byte:02x}"
        return f"({self.offset}, {self.length}, {char})"


def _find_longest_match(
    data: bytes,
    cursor: int,
    window_size: int,
    lookahead_size: int,
) -> tuple[int, int]:
    """Find the longest match for data[cursor:] inside the search buffer."""
    search_start = max(0, cursor - window_size)
    max_length = min(lookahead_size, len(data) - cursor)

    best_offset = 0
    best_length = 0

    for start in range(search_start, cursor):
        length = 0
        # Supports overlapping (run-length) matches where start + length >= cursor.
        while (
            length < max_length
            and data[start + length] == data[cursor + length]
        ):
            length += 1

        if length > best_length:
            best_length = length
            best_offset = cursor - start
            if best_length == max_length:
                break

    return best_offset, best_length


def compress_to_tokens(
    data: bytes,
    window_size: int = DEFAULT_WINDOW_SIZE,
    lookahead_size: int = DEFAULT_LOOKAHEAD_SIZE,
) -> list[LZ77Token]:
    """Compress raw bytes into a list of LZ77Token triplets."""
    if not (1 <= window_size <= 4095):
        raise ValueError("window_size must be between 1 and 4095")
    if not (1 <= lookahead_size <= 15):
        raise ValueError("lookahead_size must be between 1 and 15")

    tokens: list[LZ77Token] = []
    cursor = 0
    total = len(data)

    while cursor < total:
        offset, length = _find_longest_match(data, cursor, window_size, lookahead_size)
        if cursor + length < total:
            next_byte: int | None = data[cursor + length]
        else:
            next_byte = None

        tokens.append(LZ77Token(offset=offset, length=length, next_byte=next_byte))
        cursor += length + 1

    return tokens


def pack_tokens(tokens: list[LZ77Token], original_length: int) -> bytes:
    """Serialize LZ77 tokens into a compact binary stream."""
    output = bytearray(struct.pack(">I", original_length))
    for token in tokens:
        packed_meta = (token.offset << 4) | token.length
        next_val = 0 if token.next_byte is None else token.next_byte
        output.extend(struct.pack(">HB", packed_meta, next_val))
    return bytes(output)


def unpack_tokens(compressed: bytes) -> tuple[list[LZ77Token], int]:
    """Deserialize a binary LZ77 stream into tokens and original length."""
    if not compressed:
        return [], 0
    if len(compressed) < 4 or (len(compressed) - 4) % 3 != 0:
        raise ValueError("Corrupted LZ77 stream: invalid byte length")

    (original_length,) = struct.unpack(">I", compressed[:4])
    tokens: list[LZ77Token] = []
    reconstructed = 0

    for idx in range(4, len(compressed), 3):
        packed_meta, next_val = struct.unpack(">HB", compressed[idx : idx + 3])
        offset = packed_meta >> 4
        length = packed_meta & 0x0F
        reconstructed += length

        if reconstructed < original_length:
            next_byte: int | None = next_val
            reconstructed += 1
        else:
            next_byte = None

        tokens.append(LZ77Token(offset=offset, length=length, next_byte=next_byte))

    return tokens, original_length


def decompress_from_tokens(tokens: list[LZ77Token]) -> bytes:
    """Reconstruct raw bytes from a list of LZ77Token triplets."""
    output = bytearray()

    for token in tokens:
        if token.offset > len(output):
            raise ValueError(
                f"Invalid LZ77 offset {token.offset} at output position {len(output)}"
            )

        if token.length > 0:
            if token.offset == 0:
                raise ValueError("Invalid LZ77 token: offset cannot be 0 when length > 0")
            start = len(output) - token.offset
            # Copy byte-by-byte to properly handle overlapping matches.
            for i in range(token.length):
                output.append(output[start + i])

        if token.next_byte is not None:
            output.append(token.next_byte)

    return bytes(output)


def compress(
    data: bytes,
    window_size: int = DEFAULT_WINDOW_SIZE,
    lookahead_size: int = DEFAULT_LOOKAHEAD_SIZE,
) -> bytes:
    """Compress raw bytes using LZ77 and return the packed byte stream."""
    if not data:
        return b""
    tokens = compress_to_tokens(data, window_size=window_size, lookahead_size=lookahead_size)
    return pack_tokens(tokens, original_length=len(data))


def decompress(compressed: bytes) -> bytes:
    """Decompress a packed LZ77 byte stream back into the original bytes."""
    if not compressed:
        return b""
    tokens, original_length = unpack_tokens(compressed)
    result = decompress_from_tokens(tokens)
    if len(result) != original_length:
        raise ValueError(
            f"LZ77 length mismatch: expected {original_length} bytes, got {len(result)}"
        )
    return result
