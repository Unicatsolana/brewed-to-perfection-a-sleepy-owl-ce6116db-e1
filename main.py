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
    """Return (width, height) from the JPEG start-of-frame segment.

    Walk every segment before the frame header instead of trusting the
    first bytes: each marker must sit where the previous segment's length
    says it should, segment lengths must stay inside the file, and the
    SOF segment itself must be internally consistent. A truncated or
    mislabelled picture then fails here with the offset and marker at
    fault, rather than being copied to the gate to fail there.
    """
    if not data:
        raise ValueError("entry.jpg is empty (0 bytes), expected a 1024x1024 JPEG")
    if len(data) < 4 or data[0:2] != b"\xff\xd8":
        raise ValueError(
            "entry.jpg is not a JPEG (missing SOI marker FFD8, "
            f"starts with {data[:2].hex().upper() or 'nothing'})"
        )
    if data[-2:] != b"\xff\xd9":
        raise ValueError(
            "entry.jpg is truncated (missing EOI marker FFD9 at end of file, "
            f"ends with {data[-2:].hex().upper()})"
        )

    i = 2
    while i < len(data):
        if data[i] != 0xFF:
            raise ValueError(
                f"corrupt JPEG: expected a marker (FFxx) at offset {i}, "
                f"found byte {data[i]:02X}"
            )
        # Encoders may pad with extra FF fill bytes before a marker.
        marker_at = i
        while i < len(data) and data[i] == 0xFF:
            i += 1
        if i >= len(data):
            raise ValueError(f"truncated JPEG: marker at offset {marker_at} has no marker byte")
        marker = data[i]
        i += 1  # i now points just past the two marker bytes
        if marker == 0x00:
            raise ValueError(
                f"corrupt JPEG: stuffed FF00 at offset {marker_at} before any scan data"
            )
        if marker == 0xD9:  # EOI before a frame header
            raise ValueError("entry.jpg has no frame header (EOI FFD9 before any SOF segment)")
        if marker == 0xDA:  # SOS: scan data starts, frame header should have come first
            raise ValueError("entry.jpg has no frame header (scan data FFDA before any SOF segment)")
        if marker == 0x01 or 0xD0 <= marker <= 0xD8:
            continue  # TEM / RSTn / repeated SOI: standalone, no length field

        if i + 2 > len(data):
            raise ValueError(
                f"truncated JPEG: segment FF{marker:02X} at offset {marker_at} "
                "is missing its 2-byte length"
            )
        length = struct.unpack(">H", data[i : i + 2])[0]
        if length < 2:
            raise ValueError(
                f"corrupt JPEG: segment FF{marker:02X} at offset {marker_at} "
                f"declares invalid length {length} (minimum 2)"
            )
        if i + length > len(data):
            raise ValueError(
                f"truncated JPEG: segment FF{marker:02X} at offset {marker_at} "
                f"declares {length} bytes but only {len(data) - i} remain in the file"
            )

        if marker in (0xC0, 0xC1, 0xC2):  # SOF0 / SOF1 / SOF2
            if length < 8:
                raise ValueError(
                    f"corrupt JPEG: frame header FF{marker:02X} at offset {marker_at} "
                    f"is {length} bytes, too short to hold precision/dimensions/components"
                )
            precision = data[i + 2]
            height, width = struct.unpack(">HH", data[i + 3 : i + 7])
            components = data[i + 7]
            if precision not in (8, 12):
                raise ValueError(
                    f"entry.jpg has unsupported sample precision {precision} bits "
                    f"(frame header FF{marker:02X} at offset {marker_at})"
                )
            if width == 0 or height == 0:
                raise ValueError(
                    f"entry.jpg declares a zero dimension ({width}x{height}) "
                    f"in its frame header at offset {marker_at}"
                )
            if components == 0 or length != 8 + 3 * components:
                raise ValueError(
                    f"corrupt JPEG: frame header at offset {marker_at} declares "
                    f"{components} component(s) in {length} bytes, "
                    f"expected {8 + 3 * components} bytes for that component count"
                )
            return width, height

        i += length

    raise ValueError("no JPEG frame header (SOF0/SOF1/SOF2) found in entry.jpg")


def main(argv: list[str]) -> int:
    here = Path(__file__).resolve().parent
    source = here / "entry.jpg"
    if not source.is_file():
        raise FileNotFoundError(
            f"entry.jpg not found beside main.py (looked for {source}); "
            "the shipped picture must sit in the same directory as this script"
        )
    data = source.read_bytes()

    if len(data) > MAX_BYTES:
        raise ValueError(f"entry.jpg is {len(data)} bytes, over the 1 MiB cap")
    dims = jpeg_dimensions(data)
    if dims != EXPECTED:
        raise ValueError(
            f"entry.jpg is {dims[0]}x{dims[1]}, expected exactly "
            f"{EXPECTED[0]}x{EXPECTED[1]}; refusing to write entry.png"
        )

    output_dir = Path(argv[1]) if len(argv) > 1 else Path("/output")
    if output_dir.exists() and not output_dir.is_dir():
        raise NotADirectoryError(
            f"output path {output_dir} exists but is not a directory"
        )
    output_dir.mkdir(parents=True, exist_ok=True)
    target = output_dir / "entry.png"
    target.write_bytes(data)
    written = target.stat().st_size
    if written != len(data):
        raise OSError(
            f"short write to {target}: {written} of {len(data)} bytes on disk"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv))
