ABS_MIN = -32768
ABS_MAX = 32767


def map_pixel_to_abs(
    x: int,
    y: int,
    width: int,
    height: int,
    *,
    abs_min: int = ABS_MIN,
    abs_max: int = ABS_MAX,
) -> tuple[int, int]:
    """Map screenshot pixels onto PiKVM absolute HID coordinates."""
    if width <= 1 or height <= 1:
        raise ValueError("screen width/height must be greater than 1")
    span = abs_max - abs_min
    abs_x = abs_min + round((x / (width - 1)) * span)
    abs_y = abs_min + round((y / (height - 1)) * span)
    return abs_x, abs_y
