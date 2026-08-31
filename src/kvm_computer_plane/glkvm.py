from __future__ import annotations

import threading
import time
from pathlib import Path
from typing import Any

from .client import CometClient
from .computer import Screenshot
from .errors import AtxDisabledError, KvmPlaneError, SnapshotFormatError, UnavailableError
from .jpeg import jpeg_dimensions
from .mapping import map_pixel_to_abs
from .registry import Target
from .ws import WebSocketClient, connect_wss


class GlkvmComputer:
    """GLKVM / PiKVM Computer backend with encoder-wake snapshot recovery."""

    def __init__(self, client: CometClient, target: Target) -> None:
        self.client = client
        self.target = target
        self._held: list[str] = []
        self._hold_timer: threading.Timer | None = None
        self._ws: WebSocketClient | None = None
        self._drain_stop: threading.Event | None = None
        self._last_size: tuple[int, int] | None = None
        self._shot_seq = 0
        self.target.snapshot_dir.mkdir(parents=True, exist_ok=True)

    def status(self) -> dict[str, Any]:
        hid = self.client.get_json("/api/hid")
        streamer = self.client.get_json("/api/streamer")
        atx = self.client.get_json("/api/atx")
        msd = self.client.get_json("/api/msd")
        block = streamer.get("streamer") if isinstance(streamer, dict) else None
        hdmi = (block or {}).get("hdmi") if isinstance(block, dict) else {}
        source = (block or {}).get("source") if isinstance(block, dict) else {}
        if not source and isinstance(streamer, dict):
            source = streamer.get("source") or {}
        h264 = (block or {}).get("h264") if isinstance(block, dict) else {}
        mouse = hid.get("mouse") or {}
        keyboard = hid.get("keyboard") or {}
        return {
            "target_id": self.target.id,
            "host": self.target.host,
            "os_hint": self.target.os_hint,
            "hdmi_signal": (hdmi or {}).get("signal"),
            "streamer_offline": block is None,
            "video_online": (h264 or {}).get("online"),
            "resolution": (source or {}).get("resolution"),
            "hid_connected": hid.get("connected"),
            "keyboard_online": keyboard.get("online"),
            "mouse_online": mouse.get("online"),
            "mouse_absolute": mouse.get("absolute"),
            "mouse_output": (mouse.get("outputs") or {}).get("active"),
            "keyboard_leds": keyboard.get("leds"),
            "held_keys": list(self._held),
            "atx_enabled": atx.get("enabled"),
            "atx_power": atx.get("power"),
            "msd_connected": (msd.get("drive") or {}).get("connected"),
        }

    def screenshot(self, *, preview: bool = False) -> Screenshot:
        data = self._snapshot_bytes(preview=preview)
        dims = jpeg_dimensions(data)
        if dims is None:
            raise SnapshotFormatError("snapshot was not a JPEG")
        width, height = dims
        self._last_size = dims
        # Zero-padded sequence keeps same-second captures distinct and
        # lexically ordered (consecutive actions land under 1s apart).
        self._shot_seq += 1
        stamp = time.strftime("%Y%m%d-%H%M%S")
        path = self.target.snapshot_dir / f"{stamp}-{self._shot_seq:06d}.jpg"
        path.write_bytes(data)
        return Screenshot(path=str(path), width=width, height=height, bytes_len=len(data))

    def click(self, x: int, y: int, button: str = "left") -> None:
        self.move(x, y)
        self._mouse_button(button, True)
        self._mouse_button(button, False)

    def double_click(self, x: int, y: int) -> None:
        self.click(x, y, "left")
        time.sleep(0.08)
        self.click(x, y, "left")

    def move(self, x: int, y: int) -> None:
        mouse = self._hid_state().get("mouse") or {}
        if mouse.get("absolute") is False:
            # Home then relative-move. Recovery boot pickers often need usb_rel.
            self.client.post_json(
                "/api/hid/events/send_mouse_relative",
                params={"delta_x": -4096, "delta_y": -4096},
            )
            self.client.post_json(
                "/api/hid/events/send_mouse_relative",
                params={"delta_x": x, "delta_y": y},
            )
            return
        width, height = self.screen_size()
        abs_x, abs_y = map_pixel_to_abs(x, y, width, height)
        self.client.post_json(
            "/api/hid/events/send_mouse_move",
            params={"to_x": abs_x, "to_y": abs_y},
        )

    def move_norm(self, x: float, y: float) -> None:
        self.move(*self._norm_to_pixel(x, y))

    def click_norm(self, x: float, y: float, button: str = "left", clicks: int = 1) -> None:
        self.move_norm(x, y)
        for i in range(max(1, clicks)):
            if i:
                time.sleep(0.08)
            self._mouse_button(button, True)
            self._mouse_button(button, False)

    def scroll_norm(self, x: float, y: float, scroll_x: int = 0, scroll_y: int = 0) -> None:
        self.move_norm(x, y)
        self.client.post_json(
            "/api/hid/events/send_mouse_wheel",
            params={"delta_x": scroll_x, "delta_y": scroll_y},
        )

    def scroll(self, x: int, y: int, scroll_x: int = 0, scroll_y: int = 0) -> None:
        self.move(x, y)
        self.client.post_json(
            "/api/hid/events/send_mouse_wheel",
            params={"delta_x": scroll_x, "delta_y": scroll_y},
        )

    def type_text(self, text: str) -> None:
        # kvmd types at ~30ms/char inside this blocking POST; scale the HTTP
        # timeout so long pastes are not cut off mid-typing.
        self.client.post_json(
            "/api/hid/print",
            params={"keymap": self.target.keymap, "slow": True, "delay": 0.03},
            body=text,
            content_type="text/plain",
            timeout=max(self.client.timeout, 0.05 * len(text) + 10.0),
        )

    def keypress(self, keys: list[str]) -> None:
        if not keys:
            raise KvmPlaneError("keypress requires at least one key")
        if len(keys) == 1:
            self.client.post_json(
                "/api/hid/events/send_key",
                params={"key": keys[0], "state": True, "finish": True},
            )
            return
        self.client.post_json(
            "/api/hid/events/send_shortcut",
            params={"keys": ",".join(keys)},
        )

    def key_hold(self, keys: list[str], hold_ms: int | None = None) -> None:
        if not keys:
            raise KvmPlaneError("key_hold requires keys")
        self.key_release()
        for key in keys:
            self.client.post_json(
                "/api/hid/events/send_key",
                params={"key": key, "state": True, "finish": False},
            )
            self._held.append(key)
        max_ms = 25000
        timeout_ms = max_ms if hold_ms is None else min(hold_ms, max_ms)
        self._arm_watchdog(timeout_ms)
        if hold_ms is not None:
            time.sleep(hold_ms / 1000)
            self.key_release(keys)

    def key_release(self, keys: list[str] | None = None) -> None:
        self._cancel_watchdog()
        held = list(keys if keys is not None else self._held)
        for key in reversed(held):
            try:
                self.client.post_json(
                    "/api/hid/events/send_key",
                    params={"key": key, "state": False, "finish": True},
                )
            except KvmPlaneError:
                self.client.post_json("/api/hid/reset")
                self._held.clear()
                raise
        if keys is None:
            self._held.clear()
        else:
            self._held = [k for k in self._held if k not in keys]

    def hid_mode(self, mouse_output: str) -> dict[str, Any]:
        self.client.post_json(
            "/api/hid/set_params",
            params={"mouse_output": mouse_output},
        )
        return self.status()

    def atx(self, action: str) -> dict[str, Any]:
        state = self.client.get_json("/api/atx")
        if not state.get("enabled"):
            raise AtxDisabledError(
                "ATX reports enabled=false on this GLKVM; there is no wired power "
                "button. Apple Silicon recovery cannot be entered from HID alone."
            )
        if action == "state":
            return state
        if action in {"on", "off", "off_hard", "reset_hard"}:
            return self.client.post_json("/api/atx/power", params={"action": action})
        return self.client.post_json("/api/atx/click", params={"button": action})

    def force_release_all(self) -> None:
        """Release everything, even holds from another process: with no
        in-memory hold list, reset the HID gadget instead."""
        if self._held:
            self.key_release()
        else:
            self.client.post_json("/api/hid/reset")

    def close(self, release_keys: bool = True) -> None:
        if release_keys:
            self.key_release()
        else:
            # Deliberately leave keys held on the device (CLI hold-across-
            # reboot); just disarm the in-process watchdog.
            self._cancel_watchdog()
        if self._drain_stop is not None:
            self._drain_stop.set()
            self._drain_stop = None
        if self._ws is not None:
            self._ws.close()
            self._ws = None

    def _snapshot_bytes(self, *, preview: bool) -> bytes:
        try:
            data = self._raw_snapshot(preview=preview)
        except UnavailableError:
            self._wake_streamer()
            data = self._wait_snapshot(preview=preview)
        if not data.startswith(b"\xff\xd8"):
            self._flip_mjpeg()
            data = self._wait_snapshot(preview=preview)
        if not data.startswith(b"\xff\xd8"):
            raise SnapshotFormatError(
                f"snapshot was not JPEG (header {data[:8]!r}); encoder may be H.264-only"
            )
        return data

    def _raw_snapshot(self, *, preview: bool) -> bytes:
        return self.client.request(
            "GET",
            "/api/streamer/snapshot",
            params={"preview": preview, "preview_quality": 90},
        )

    def _wait_snapshot(self, *, preview: bool, wait: float = 12.0) -> bytes:
        deadline = time.monotonic() + wait
        last: UnavailableError | None = None
        while time.monotonic() < deadline:
            try:
                return self._raw_snapshot(preview=preview)
            except UnavailableError as exc:
                last = exc
                time.sleep(0.5)
        if last:
            raise last
        raise UnavailableError("streamer did not produce a snapshot")

    def _wake_streamer(self) -> None:
        if self._ws is None:
            self._ws = connect_wss(
                self.client.host_header,
                "/api/ws",
                {
                    "X-KVMD-User": self.client.user,
                    "X-KVMD-Passwd": self.client.password,
                },
                insecure=self.client.insecure,
                ssl_context=self.client.context,
            )
            self._drain_stop = threading.Event()
            thread = threading.Thread(target=self._drain_ws, name="glkvm-ws-drain", daemon=True)
            thread.start()
        deadline = time.monotonic() + 12
        while time.monotonic() < deadline:
            state = self.client.get_json("/api/streamer")
            if isinstance(state, dict) and state.get("streamer") is not None:
                return
            time.sleep(0.3)

    def _drain_ws(self) -> None:
        stop = self._drain_stop
        ws = self._ws
        if stop is None or ws is None:
            return
        while not stop.is_set():
            try:
                if ws.recv(timeout=1.0) is None and stop.is_set():
                    break
            except Exception:
                break

    def _flip_mjpeg(self) -> None:
        params = self.client.get_json("/api/streamer").get("params") or {}
        if "video_format" not in params:
            return
        if params.get("video_format") == 1:
            return
        self.client.post_json("/api/streamer/set_params", params={"video_format": 1})
        time.sleep(0.8)

    def screen_size(self, refresh: bool = False) -> tuple[int, int]:
        """Screen size from the last screenshot, else the streamer resolution,
        else a fresh screenshot. The single cache for all coordinate math."""
        if self._last_size and not refresh:
            return self._last_size
        streamer = self.client.get_json("/api/streamer")
        block = streamer.get("streamer") if isinstance(streamer, dict) else None
        source = (block or {}).get("source") if isinstance(block, dict) else {}
        if not source and isinstance(streamer, dict):
            source = streamer.get("source") or {}
        res = source.get("resolution") if isinstance(source, dict) else None
        width = (res or {}).get("width")
        height = (res or {}).get("height")
        if width and height:
            self._last_size = (int(width), int(height))
            return self._last_size
        shot = self.screenshot()
        return shot.width, shot.height

    def _hid_state(self) -> dict[str, Any]:
        state = self.client.get_json("/api/hid")
        return state if isinstance(state, dict) else {}

    def _norm_to_pixel(self, x: float, y: float) -> tuple[int, int]:
        if not (0.0 <= x <= 1.0 and 0.0 <= y <= 1.0):
            raise KvmPlaneError("normalized coordinates must be within 0.0-1.0")
        width, height = self.screen_size()
        return round(x * (width - 1)), round(y * (height - 1))

    def _mouse_button(self, button: str, state: bool) -> None:
        self.client.post_json(
            "/api/hid/events/send_mouse_button",
            params={"button": button, "state": state},
        )

    def _arm_watchdog(self, timeout_ms: int) -> None:
        self._cancel_watchdog()
        timer = threading.Timer(timeout_ms / 1000, self._watchdog_release)
        timer.daemon = True
        timer.start()
        self._hold_timer = timer

    def _cancel_watchdog(self) -> None:
        if self._hold_timer is not None:
            self._hold_timer.cancel()
            self._hold_timer = None

    def _watchdog_release(self) -> None:
        try:
            self.key_release()
        except KvmPlaneError:
            pass
