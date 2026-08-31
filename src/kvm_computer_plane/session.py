from __future__ import annotations

import os
import time
from pathlib import Path

from .audit import AuditLog
from .client import CometClient
from .computer import Computer, Screenshot
from .errors import ReadOnlyError
from .glkvm import GlkvmComputer
from .registry import Target, find_target, load_registry, resolve_password


class PlaneSession:
    def __init__(
        self,
        computer: Computer,
        target: Target,
        *,
        read_only: bool = False,
        audit: AuditLog | None = None,
    ) -> None:
        self.computer = computer
        self.target = target
        self.read_only = read_only
        self.audit = audit or AuditLog(Path("/tmp/kvm-plane/audit.jsonl"))

    @classmethod
    def from_env(cls, target_key: str | None = None) -> PlaneSession:
        from .registry import default_registry_path

        targets = load_registry(default_registry_path())
        key = target_key or os.environ.get("KVM_PLANE_TARGET") or targets[0].id
        target = find_target(targets, key)
        password = resolve_password()
        client = CometClient(target.host, target.user, password)
        computer = GlkvmComputer(client, target)
        read_only = os.environ.get("KVM_PLANE_READ_ONLY", "").lower() in {"1", "true", "yes"}
        return cls(computer, target, read_only=read_only)

    def status(self) -> dict:
        status = self.computer.status()
        status["read_only"] = self.read_only
        self.audit.write("status", target=self.target.id, **_safe(status))
        return status

    def screenshot(self, preview: bool = False) -> Screenshot:
        shot = self.computer.screenshot(preview=preview)
        self.audit.write(
            "screenshot",
            target=self.target.id,
            path=shot.path,
            width=shot.width,
            height=shot.height,
        )
        return shot

    def click(self, x: int, y: int, button: str = "left") -> Screenshot:
        self._require_input("click")
        self.computer.click(x, y, button)
        time.sleep(0.35)
        return self.screenshot()

    def double_click(self, x: int, y: int) -> Screenshot:
        self._require_input("double_click")
        self.computer.double_click(x, y)
        time.sleep(0.35)
        return self.screenshot()

    def move(self, x: int, y: int) -> dict:
        self._require_input("move")
        self.computer.move(x, y)
        self.audit.write("move", target=self.target.id, x=x, y=y)
        return {"ok": True, "x": x, "y": y}

    def move_norm(self, x: float, y: float) -> dict:
        self._require_input("move_norm")
        self.computer.move_norm(x, y)
        self.audit.write("move_norm", target=self.target.id, x=x, y=y)
        return {"ok": True, "x": x, "y": y}

    def scroll(self, x: int, y: int, scroll_x: int = 0, scroll_y: int = 0) -> Screenshot:
        self._require_input("scroll")
        self.computer.scroll(x, y, scroll_x, scroll_y)
        time.sleep(0.25)
        return self.screenshot()

    def type_text(self, text: str) -> Screenshot:
        self._require_input("type")
        self.computer.type_text(text)
        self.audit.write("type", target=self.target.id, n=len(text))
        time.sleep(0.2)
        return self.screenshot()

    def keypress(self, keys: list[str], settle: float = 0.25) -> Screenshot:
        self._require_input("keypress")
        self.computer.keypress(keys)
        self.audit.write("keypress", target=self.target.id, keys=keys)
        time.sleep(settle)
        return self.screenshot()

    def key_hold(self, keys: list[str], hold_ms: int | None = None) -> dict:
        self._require_input("key_hold")
        self.computer.key_hold(keys, hold_ms=hold_ms)
        self.audit.write("key_hold", target=self.target.id, keys=keys, hold_ms=hold_ms)
        return {"ok": True, "held": keys, "hold_ms": hold_ms}

    def key_release(self, keys: list[str] | None = None) -> Screenshot:
        self._require_input("key_release")
        self.computer.key_release(keys)
        self.audit.write("key_release", target=self.target.id, keys=keys)
        time.sleep(0.2)
        return self.screenshot()

    def hid_mode(self, mouse_output: str) -> dict:
        self._require_input("hid_mode")
        status = self.computer.hid_mode(mouse_output)
        self.audit.write("hid_mode", target=self.target.id, mouse_output=mouse_output)
        return status

    def atx(self, action: str, confirm: bool = False) -> dict:
        self._require_input("atx")
        if action != "state" and not confirm:
            raise ReadOnlyError("ATX action requires confirm=true")
        result = self.computer.atx(action)
        self.audit.write("atx", target=self.target.id, action=action)
        return result

    def wait(self, seconds: float) -> Screenshot:
        time.sleep(max(0.0, seconds))
        return self.screenshot()

    def _require_input(self, op: str) -> None:
        if self.read_only:
            raise ReadOnlyError(f"{op} blocked: KVM_PLANE_READ_ONLY is set")


def _safe(status: dict) -> dict:
    skip = {"keyboard_leds"}
    return {k: v for k, v in status.items() if k not in skip}
