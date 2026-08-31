from __future__ import annotations

import time
from pathlib import Path

from .computer import Screenshot
from .errors import AtxDisabledError, KvmPlaneError
from .jpeg import stub_jpeg


class FakeComputer:
    def __init__(self, snapshot_dir: Path, width: int = 1280, height: int = 800) -> None:
        self.snapshot_dir = snapshot_dir
        self.snapshot_dir.mkdir(parents=True, exist_ok=True)
        self.width = width
        self.height = height
        self.events: list[tuple] = []
        self._held: list[str] = []
        self.mouse_output = "usb"
        self.mouse_absolute = True

    def status(self) -> dict:
        return {
            "target_id": "fake",
            "host": "127.0.0.1",
            "os_hint": "mac",
            "hdmi_signal": True,
            "streamer_offline": False,
            "video_online": True,
            "resolution": {"width": self.width, "height": self.height},
            "hid_connected": True,
            "keyboard_online": True,
            "mouse_online": True,
            "mouse_absolute": self.mouse_absolute,
            "mouse_output": self.mouse_output,
            "keyboard_leds": {"caps": False, "num": False, "scroll": False},
            "held_keys": list(self._held),
            "atx_enabled": False,
            "atx_power": "off",
            "msd_connected": False,
        }

    def screenshot(self, *, preview: bool = False) -> Screenshot:
        data = stub_jpeg(self.width, self.height)
        path = self.snapshot_dir / f"{time.strftime('%Y%m%d-%H%M%S')}-{len(self.events):06d}.jpg"
        path.write_bytes(data)
        self.events.append(("screenshot", preview, str(path)))
        return Screenshot(path=str(path), width=self.width, height=self.height, bytes_len=len(data))

    def click(self, x: int, y: int, button: str = "left") -> None:
        self.events.append(("click", x, y, button))

    def double_click(self, x: int, y: int) -> None:
        self.click(x, y)
        self.click(x, y)
        self.events.append(("double_click", x, y))

    def move(self, x: int, y: int) -> None:
        self.events.append(("move", x, y))

    def move_norm(self, x: float, y: float) -> None:
        self._check_norm(x, y)
        self.events.append(("move_norm", x, y))

    def click_norm(self, x: float, y: float, button: str = "left", clicks: int = 1) -> None:
        self._check_norm(x, y)
        self.events.append(("click_norm", x, y, button, clicks))

    def scroll_norm(self, x: float, y: float, scroll_x: int = 0, scroll_y: int = 0) -> None:
        self._check_norm(x, y)
        self.events.append(("scroll_norm", x, y, scroll_x, scroll_y))

    def screen_size(self, refresh: bool = False) -> tuple[int, int]:
        return self.width, self.height

    def _check_norm(self, x: float, y: float) -> None:
        if not (0.0 <= x <= 1.0 and 0.0 <= y <= 1.0):
            raise KvmPlaneError("normalized coordinates must be within 0.0-1.0")

    def scroll(self, x: int, y: int, scroll_x: int = 0, scroll_y: int = 0) -> None:
        self.events.append(("scroll", x, y, scroll_x, scroll_y))

    def type_text(self, text: str) -> None:
        self.events.append(("type", text))

    def keypress(self, keys: list[str]) -> None:
        self.events.append(("keypress", tuple(keys)))

    def key_hold(self, keys: list[str], hold_ms: int | None = None) -> None:
        self._held = list(keys)
        self.events.append(("key_hold", tuple(keys), hold_ms))
        if hold_ms is not None:
            self.key_release(keys)

    def key_release(self, keys: list[str] | None = None) -> None:
        self.events.append(("key_release", tuple(keys) if keys else None))
        self._held = []

    def hid_mode(self, mouse_output: str) -> dict:
        self.mouse_output = mouse_output
        self.mouse_absolute = mouse_output != "usb_rel"
        self.events.append(("hid_mode", mouse_output))
        return self.status()

    def atx(self, action: str) -> dict:
        raise AtxDisabledError("ATX reports enabled=false on fake backend")

    def force_release_all(self) -> None:
        self.events.append(("force_release_all",))
        self._held = []

    def close(self, release_keys: bool = True) -> None:
        self.events.append(("close", release_keys))
        if release_keys:
            self.key_release()
