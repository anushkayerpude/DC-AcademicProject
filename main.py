"""CLI demo and benchmark comparing LZ77 and LZW compression."""

from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

import lz77
import lzw


def build_sample_datasets() -> list[tuple[str, bytes]]:
    """Return built-in sample datasets illustrating different compressibility profiles."""
    repetitive = ("ABABABABABABABAB" * 60).encode("ascii")
    english_prose = (
        "Data compression reduces the number of bits needed to represent information. "
        "Lossless data compression allows the exact original data to be reconstructed "
        "from the compressed data. LZ77 uses a sliding window over previously seen "
        "bytes, while LZW builds a dictionary of repeated substrings on the fly. "
     * 8
    ).encode("ascii")
    dna_sequence = (
        "ATGCTAGCTAGCTAGCTAGCATGCGTACGTAGCTAGCTAGCATGCTAG"
        "CGTACGTAGCTAGCTAGCTAGCATGCTAGCTAGCTAGCATGCGTACGT"
    * 12
    ).encode("ascii")
    source_like = (
        "def process_item(item, cache):\n"
        "    if item in cache:\n"
        "        return cache[item]\n"
        "    result = item.strip().lower()\n"
        "    cache[item] = result\n"
        "    return result\n\n"
    * 10
    ).encode("ascii")
    # Deterministic pseudo-random incompressible bytes (fixed seed for reproducible output).
    import random

    rng = random.Random(42)
    random_bytes = rng.randbytes(1024)

    return [
        ("Repetitive (AB...)", repetitive),
        ("English Prose", english_prose),
        ("DNA Sequence", dna_sequence),
        ("Source Code-like", source_like),
        ("Random Bytes", random_bytes),
    ]


def benchmark(name: str, data: bytes) -> list[dict[str, object]]:
    """Compress, decompress, verify, and measure both LZ77 and LZW on `data`."""
    results: list[dict[str, object]] = []
    orig_len = len(data)

    for algo_name, enc_fn, dec_fn in (
        ("LZ77", lz77.compress, lz77.decompress),
        ("LZW", lzw.compress, lzw.decompress),
    ):
        t0 = time.perf_counter()
        compressed = enc_fn(data)
        enc_ms = (time.perf_counter() - t0) * 1000.0

        t1 = time.perf_counter()
        decompressed = dec_fn(compressed)
        dec_ms = (time.perf_counter() - t1) * 1000.0

        if decompressed != data:
            raise AssertionError(f"{algo_name} round-trip failed on dataset {name!r}!")

        comp_len = len(compressed)
        ratio = (orig_len / comp_len) if comp_len > 0 else 1.0
        savings = ((1 - comp_len / orig_len) * 100.0) if orig_len > 0 else 0.0

        results.append(
            {
                "dataset": name,
                "algorithm": algo_name,
                "original_bytes": orig_len,
                "compressed_bytes": comp_len,
                "ratio": ratio,
                "savings_pct": savings,
                "enc_ms": enc_ms,
                "dec_ms": dec_ms,
                "verified": True,
            }
        )

    return results


def print_comparison_table(rows: list[dict[str, object]]) -> None:
    """Pretty-print benchmark results as an ASCII table."""
    header = (
        f"{'Dataset':<20} {'Algo':<6} {'Orig (B)':>9} {'Comp (B)':>9} "
        f"{'Ratio':>7} {'Saved':>8} {'Enc (ms)':>9} {'Dec (ms)':>9} {'OK':>4}"
    )
    sep = "-" * len(header)
    print(sep)
    print(header)
    print(sep)
    for r in rows:
        ok = "YES" if r["verified"] else "NO"
        print(
            f"{r['dataset']:<20} {r['algorithm']:<6} {r['original_bytes']:>9} "
            f"{r['compressed_bytes']:>9} {r['ratio']:>6.2f}x {r['savings_pct']:>7.1f}% "
            f"{r['enc_ms']:>9.2f} {r['dec_ms']:>9.2f} {ok:>4}"
        )
    print(sep)


def _fmt_bytes(b: bytes) -> str:
    try:
        return repr(b.decode("ascii"))
    except UnicodeDecodeError:
        return b.hex()


def print_trace(text: str) -> None:
    """Display step-by-step LZ77 tokens and LZW dictionary entries for a short input."""
    data = text.encode("utf-8")
    print(f"\nInput ({len(data)} bytes): {text!r}\n")

    # LZ77 Trace
    tokens = lz77.compress_to_tokens(data)
    print("=== LZ77 Tokens: (offset, length, next_char) ===")
    for i, tok in enumerate(tokens, start=1):
        print(f"  {i:>2}. {tok.format_readable()}")
    packed_lz77 = lz77.pack_tokens(tokens, len(data))
    print(f"LZ77 total: {len(tokens)} tokens -> {len(packed_lz77)} packed bytes (incl. 4-byte header)")
    assert lz77.decompress(packed_lz77) == data

    # LZW Trace
    steps: list[lzw.LZWStep] = []
    codes = lzw.compress_to_codes(data, trace=steps)
    print("\n=== LZW Encoding Steps (initial dict: 0..255 = single bytes) ===")
    print(f"  {'Step':>4}  {'Current':<12} {'Next':<6} {'Out Code':>8}  {'Added Entry'}")
    print("  " + "-" * 56)
    for i, st in enumerate(steps, start=1):
        nxt = "EOF" if st.next_byte is None else _fmt_bytes(bytes([st.next_byte]))
        added = (
            f"{st.added_code} = {_fmt_bytes(st.added_entry)}"
            if st.added_code is not None and st.added_entry is not None
            else "-"
        )
        print(f"  {i:>4}  {_fmt_bytes(st.current):<12} {nxt:<6} {st.output_code:>8}  {added}")

    packed_lzw = lzw.pack_codes(codes)
    print(f"\nLZW codes: {codes}")
    print(f"LZW total: {len(codes)} codes -> {len(packed_lzw)} packed bytes (incl. 1-byte header)")
    assert lzw.decompress(packed_lzw) == data
    print("\nRound-trip verification: BOTH LZ77 and LZW decoded identically to original.")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Compare LZ77 and LZW lossless data compression algorithms."
    )
    source = parser.add_mutually_exclusive_group()
    source.add_argument(
        "--text",
        type=str,
        help="Compress and benchmark a custom text string.",
    )
    source.add_argument(
        "--file",
        type=Path,
        help="Compress and benchmark a file on disk.",
    )
    parser.add_argument(
        "--trace",
        action="store_true",
        help="Show step-by-step LZ77 tokens and LZW dictionary construction.",
    )
    parser.add_argument(
        "--save-dir",
        type=Path,
        help="Optional directory to write .lz77, .lzw, and restored files when using --file.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)

    if args.trace:
        sample = args.text if args.text is not None else "ABABABA_TOBEORNOTTOBE"
        print_trace(sample)
        return 0

    rows: list[dict[str, object]] = []

    if args.text is not None:
        rows.extend(benchmark("Custom Text", args.text.encode("utf-8")))
    elif args.file is not None:
        if not args.file.is_file():
            print(f"Error: file not found: {args.file}", file=sys.stderr)
            return 1
        data = args.file.read_bytes()
        label = args.file.name[:20]
        rows.extend(benchmark(label, data))

        if args.save_dir is not None:
            args.save_dir.mkdir(parents=True, exist_ok=True)
            base = args.file.name
            c_lz77 = lz77.compress(data)
            c_lzw = lzw.compress(data)
            (args.save_dir / f"{base}.lz77").write_bytes(c_lz77)
            (args.save_dir / f"{base}.lzw").write_bytes(c_lzw)
            (args.save_dir / f"{base}.from_lz77").write_bytes(lz77.decompress(c_lz77))
            (args.save_dir / f"{base}.from_lzw").write_bytes(lzw.decompress(c_lzw))
            print(f"Saved compressed and restored files in {args.save_dir}{os.sep}")
    else:
        for name, data in build_sample_datasets():
            rows.extend(benchmark(name, data))

    print("\nLZ77 vs LZW Compression Benchmark\n")
    print_comparison_table(rows)
    print(
        "\nNotes:\n"
        "- Ratio = Original Bytes / Compressed Bytes (higher is better; < 1.00x means expansion).\n"
        "- LZ77 uses textbook 3-byte (offset, length, next_byte) triplets + 4-byte length header,\n"
        "  so short/random literals expand (3B per unmatched byte), while repeated runs shrink sharply.\n"
        "- LZW uses 12-bit fixed-width dictionary codes (max 4096 entries) + 1-byte header.\n"
        "- Run `python3 main.py --trace --text \"TOBEORNOTTOBE\"` for a step-by-step walkthrough.\n"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
