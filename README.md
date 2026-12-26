# LZ77 vs LZW — Undergraduate Data Compression Assignment

A small, self-contained Python project (zero external dependencies) that implements and compares two classic lossless compression algorithms from scratch:

- **LZ77** (Lempel-Ziv 1977) — sliding-window compression using `(offset, length, next_byte)` triplets
- **LZW** (Lempel-Ziv-Welch 1984) — dictionary-based compression with fixed-width bit-packed codes

## Project Structure

| File | Description |
| :--- | :--- |
| `lz77.py` | From-scratch LZ77 encoder/decoder, binary packer, and readable token formatter |
| `lzw.py` | From-scratch LZW encoder/decoder, bit-packer, and step-by-step trace recorder |
| `main.py` | CLI benchmark comparing both algorithms on sample data, custom text, or files, plus `--trace` mode |
| `test_compression.py` | Unit tests covering edge cases (empty input, overlapping matches, KwKwK, UTF-8, binary data, dictionary cap) |
| `images/` | Output screenshots and compression ratio comparison chart |

## Quick Start

Requires Python 3.10+.

```bash
# 1. Run the built-in benchmark comparison table
python3 main.py

# 2. Print a step-by-step trace of LZ77 tokens and LZW dictionary entries
python3 main.py --trace --text "TOBEORNOTTOBEORTOBEORNOT"

# 3. Benchmark your own text
python3 main.py --text "hello world hello world hello world"

# 4. Benchmark a file (and optionally save .lz77 / .lzw / restored files)
python3 main.py --file path/to/input.txt --save-dir out

# 5. Run unit tests
python3 -m unittest -v
```

## Sample Outputs

### Benchmark Output (`python3 main.py`)
![Benchmark Output](images/benchmark_output.png)

### Compression Ratio Comparison
![LZ77 vs LZW Compression Ratio Comparison Chart](images/comparison_chart.png)

### Step-by-Step Trace (`python3 main.py --trace --text "ABABABA"`)
![Step-by-Step Trace Output](images/trace_output.png)

### Unit Tests (`python3 -m unittest -v`)
![Unit Test Output](images/tests_output.png)

## How the Algorithms Work

### LZ77 (`lz77.py`)
- Maintains a **sliding search buffer** (default `window_size = 4095`, 12 bits) and a **lookahead buffer** (default `lookahead_size = 15`, 4 bits).
- At each position, searches backward for the longest matching substring (including overlapping/run-length matches) and emits a triplet: `(offset, length, next_byte)`.
- Binary format: 4-byte original length header + 3 bytes per token (`>HB`: 12-bit offset + 4-bit length + 8-bit `next_byte`).
- **Key observation for reports:** Because every unmatched literal costs a full 3-byte triplet, textbook LZ77 expands random/short text, while strongly repeating patterns compress sharply (up to a 15-byte match in 3 bytes).

### LZW (`lzw.py`)
- Initializes a dictionary with all 256 single-byte entries (`0..255`).
- Greedily matches the longest known prefix `current`, outputs its code, and inserts `current + next_byte` into the dictionary (up to `2^max_bits` entries, default `max_bits = 12` → 4096 entries).
- Decoder rebuilds the exact same dictionary on the fly and handles the classic **KwKwK** special case (`code == next_code`).
- Binary format: 1-byte `max_bits` header + MSB-first bit-packed `max_bits`-wide codes.

## Quick Comparison

| Property | LZ77 | LZW |
| :--- | :--- | :--- |
| Approach | Sliding window back-references | Adaptive phrase dictionary |
| Encoded unit | `(offset, length, next_byte)` triplet | Fixed-width integer code (12-bit default) |
| Dictionary transmitted? | No (history is the window) | No (rebuilt during decode) |
| Strengths | Great on long/run-length repeats | Compact on prose and recurring phrases |
| Main weakness (basic form) | 3-byte triplet overhead on literals | Fixed dictionary fills up on changing data |
| Famous descendants | DEFLATE (gzip, PNG, ZIP) | GIF, TIFF, UNIX `compress` |
