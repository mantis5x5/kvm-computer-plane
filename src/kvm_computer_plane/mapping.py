ABS_MIN = -32768
ABS_MAX = 32767


def map_norm_to_abs(
    nx: float,
    ny: float,
    width: int,
    height: int,
    *,
    abs_min: int = ABS_MIN,
    abs_max: int = ABS_MAX,
) -> tuple[int, int]:
    """Map TinyPilot-style 0.0-1.0 coordinates onto absolute HID coordinates."""
    if not (0.0 <= nx <= 1.0 and 0.0 <= ny <= 1.0):
        raise ValueError("normalized coordinates must be within 0.0-1.0")
    px = round(nx * (width - 1))
    py = round(ny * (height - 1))
    return map_pixel_to_abs(px, py, width, height, abs_min=abs_min, abs_max=abs_max)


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
