#!/usr/bin/env python3
"""Write the sleepy owl barista picture to <output_dir>/entry.png.

The shipped picture is a 1024x1024 JPEG (entry.jpg beside this file);
the gate accepts PNG or JPEG bytes at that path, at most 1 MiB.
Standard library only.
"""

import struct
import sys
from pathlib import Path

MAX_BYTES = 1_048_576
EXPECTED = (1024, 1024)


def jpeg_dimensions(data: bytes) -> tuple[int, int]:
    """Return (width, height) from the JPEG start-of-frame segment."""
    if len(data) < 4 or data[0:2] != b"\xff\xd8":
        raise ValueError("entry.jpg is not a JPEG (missing SOI marker)")
    i = 2
    while i + 4 <= len(data):
        if data[i] != 0xFF:
            raise ValueError("corrupt JPEG segment")
        marker = data[i + 1]
        if marker in (0xC0, 0xC1, 0xC2):  # SOF0 / SOF1 / SOF2
            height, width = struct.unpack(">HH", data[i + 5 : i + 9])
            return width, height
        if marker == 0xDA:  # start of scan: no frame header found
            break
        length = struct.unpack(">H", data[i + 2 : i + 4])[0]
        i += 2 + length
    raise ValueError("no JPEG frame header found")


def main(argv: list[str]) -> int:
    here = Path(__file__).resolve().parent
    data = (here / "entry.jpg").read_bytes()

    if len(data) > MAX_BYTES:
        raise ValueError(f"entry.jpg is {len(data)} bytes, over the 1 MiB cap")
    dims = jpeg_dimensions(data)
    if dims != EXPECTED:
        raise ValueError(f"entry.jpg is {dims[0]}x{dims[1]}, expected 1024x1024")

    output_dir = Path(argv[1]) if len(argv) > 1 else Path("/output")
    output_dir.mkdir(parents=True, exist_ok=True)
    (output_dir / "entry.png").write_bytes(data)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
