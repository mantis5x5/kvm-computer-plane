def jpeg_dimensions(data: bytes) -> tuple[int, int] | None:
    """Return (width, height) from a JPEG SOF marker, or None."""
    if len(data) < 4 or data[:2] != b"\xff\xd8":
        return None
    i = 2
    end = len(data)
    while i + 9 < end:
        if data[i] != 0xFF:
            i += 1
            continue
        marker = data[i + 1]
        if marker in (0xC0, 0xC1, 0xC2):
            height = int.from_bytes(data[i + 5 : i + 7], "big")
            width = int.from_bytes(data[i + 7 : i + 9], "big")
            return width, height
        if marker in (0xD8, 0xD9) or 0xD0 <= marker <= 0xD7 or marker == 0x01:
            i += 2
            continue
        if i + 4 > end:
            break
        length = int.from_bytes(data[i + 2 : i + 4], "big")
        i += 2 + length
    return None


def stub_jpeg(width: int, height: int) -> bytes:
    """Minimal SOF0 JPEG used by the fake backend and tests."""
    return (
        b"\xff\xd8\xff\xc0\x00\x0b\x08"
        + height.to_bytes(2, "big")
        + width.to_bytes(2, "big")
        + b"\x03\x01\x11\x00\xff\xd9"
    )
