"""From-scratch LZW (Lempel-Ziv-Welch) dictionary compression and decompression.

Starts with a 256-entry dictionary mapping every single byte (0..255) to its code.
New substrings are added as codes 256..(2^max_bits - 1).

Binary format:
  - 1-byte unsigned integer: max_bits (default 12, range 9..16)
  - Bit-packed stream of `max_bits`-wide unsigned integer codes (MSB first)
    Any trailing padding bits (< max_bits) at the end are discarded on decode.
"""

from __future__ import annotations

from dataclasses import dataclass

DEFAULT_MAX_BITS = 12  # 4096 max dictionary entries


@dataclass(frozen=True)
class LZWStep:
    """Trace record capturing one encoding step for educational display."""

    current: bytes
    next_byte: int | None
    output_code: int
    added_code: int | None
    added_entry: bytes | None


def compress_to_codes(
    data: bytes,
    max_bits: int = DEFAULT_MAX_BITS,
    trace: list[LZWStep] | None = None,
) -> list[int]:
    """Compress raw bytes into a list of integer LZW codes."""
    if not (9 <= max_bits <= 16):
        raise ValueError("max_bits must be between 9 and 16")
    if not data:
        return []

    max_dict_size = 1 << max_bits
    dictionary: dict[bytes, int] = {bytes([i]): i for i in range(256)}
    next_code = 256

    codes: list[int] = []
    current = data[:1]

    for byte in data[1:]:
        candidate = current + bytes([byte])
        if candidate in dictionary:
            current = candidate
        else:
            out_code = dictionary[current]
            codes.append(out_code)

            added_code: int | None = None
            added_entry: bytes | None = None
            if next_code < max_dict_size:
                dictionary[candidate] = next_code
                added_code = next_code
                added_entry = candidate
                next_code += 1

            if trace is not None:
                trace.append(
                    LZWStep(
                        current=current,
                        next_byte=byte,
                        output_code=out_code,
                        added_code=added_code,
                        added_entry=added_entry,
                    )
                )
            current = bytes([byte])

    final_code = dictionary[current]
    codes.append(final_code)
    if trace is not None:
        trace.append(
            LZWStep(
                current=current,
                next_byte=None,
                output_code=final_code,
                added_code=None,
                added_entry=None,
            )
        )

    return codes


def decompress_from_codes(
    codes: list[int],
    max_bits: int = DEFAULT_MAX_BITS,
) -> bytes:
    """Reconstruct raw bytes from a list of integer LZW codes."""
    if not (9 <= max_bits <= 16):
        raise ValueError("max_bits must be between 9 and 16")
    if not codes:
        return b""

    max_dict_size = 1 << max_bits
    dictionary: dict[int, bytes] = {i: bytes([i]) for i in range(256)}
    next_code = 256

    first_code = codes[0]
    if first_code not in dictionary:
        raise ValueError(f"Invalid initial LZW code: {first_code}")

    previous = dictionary[first_code]
    output = bytearray(previous)

    for code in codes[1:]:
        if code in dictionary:
            entry = dictionary[code]
        elif code == next_code:
            # Classic KwKwK edge case where the code references the entry being built.
            entry = previous + previous[:1]
        else:
            raise ValueError(f"Invalid LZW code: {code}")

        output.extend(entry)

        if next_code < max_dict_size:
            dictionary[next_code] = previous + entry[:1]
            next_code += 1

        previous = entry

    return bytes(output)


def pack_codes(codes: list[int], max_bits: int = DEFAULT_MAX_BITS) -> bytes:
    """Bit-pack fixed-width LZW codes (MSB first) with a 1-byte header."""
    if not (9 <= max_bits <= 16):
        raise ValueError("max_bits must be between 9 and 16")

    output = bytearray([max_bits])
    bit_buffer = 0
    bit_count = 0

    for code in codes:
        bit_buffer = (bit_buffer << max_bits) | code
        bit_count += max_bits
        while bit_count >= 8:
            bit_count -= 8
            output.append((bit_buffer >> bit_count) & 0xFF)
            bit_buffer &= (1 << bit_count) - 1

    if bit_count > 0:
        output.append((bit_buffer << (8 - bit_count)) & 0xFF)

    return bytes(output)


def unpack_codes(compressed: bytes) -> tuple[list[int], int]:
    """Unpack a bit-packed LZW stream into (codes, max_bits)."""
    if not compressed:
        return [], DEFAULT_MAX_BITS

    max_bits = compressed[0]
    if not (9 <= max_bits <= 16):
        raise ValueError(f"Corrupted LZW stream: invalid max_bits header {max_bits}")

    codes: list[int] = []
    bit_buffer = 0
    bit_count = 0
    mask = (1 << max_bits) - 1

    for byte in compressed[1:]:
        bit_buffer = (bit_buffer << 8) | byte
        bit_count += 8
        while bit_count >= max_bits:
            bit_count -= max_bits
            codes.append((bit_buffer >> bit_count) & mask)
            bit_buffer &= (1 << bit_count) - 1

    return codes, max_bits


def compress(data: bytes, max_bits: int = DEFAULT_MAX_BITS) -> bytes:
    """Compress raw bytes using LZW and return the bit-packed byte stream."""
    if not data:
        return b""
    codes = compress_to_codes(data, max_bits=max_bits)
    return pack_codes(codes, max_bits=max_bits)


def decompress(compressed: bytes) -> bytes:
    """Decompress a bit-packed LZW byte stream back into the original bytes."""
    if not compressed:
        return b""
    codes, max_bits = unpack_codes(compressed)
    return decompress_from_codes(codes, max_bits=max_bits)
