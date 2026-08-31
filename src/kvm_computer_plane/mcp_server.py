"""Stdlib MCP stdio server exposing CUA-shaped KVM tools."""

from __future__ import annotations

import json
import sys
from typing import Any, Callable

from .computer import Screenshot
from .errors import KvmPlaneError
from .session import PlaneSession

PROTOCOLS = ("2025-06-18", "2025-03-26", "2024-11-05")
INSTRUCTIONS = (
    "This is out-of-band IP-KVM computer use (HDMI pixels + USB HID), not "
    "Playwright. Screenshot, then one action, then screenshot. Screenshots are "
    "saved to a file path — use read_file on that path to see the Mac. Prefer "
    "keyboard. For Intel Recovery hold MetaLeft+KeyR across reboot; for Apple "
    "Silicon a physical power-button hold is required because ATX is unwired. "
    "Do not click Disk Utility Erase until the confirm dialog is visible in a "
    "screenshot. Stop at macOS Setup Assistant."
)


TOOLS: list[dict[str, Any]] = [
    {
        "name": "kvm_status",
        "description": "HDMI/HID/ATX readiness for the selected GLKVM target.",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
    },
    {
        "name": "computer_screenshot",
        "description": "Capture the KVM HDMI frame. Returns a JPEG path to read_file.",
        "inputSchema": {
            "type": "object",
            "properties": {"preview": {"type": "boolean", "default": False}},
            "additionalProperties": False,
        },
    },
    {
        "name": "computer_click",
        "description": "Click at screenshot pixel coordinates, then screenshot.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "x": {"type": "integer"},
                "y": {"type": "integer"},
                "button": {"type": "string", "default": "left"},
            },
            "required": ["x", "y"],
            "additionalProperties": False,
        },
    },
    {
        "name": "computer_double_click",
        "description": "Double-click at screenshot pixels, then screenshot.",
        "inputSchema": {
            "type": "object",
            "properties": {"x": {"type": "integer"}, "y": {"type": "integer"}},
            "required": ["x", "y"],
            "additionalProperties": False,
        },
    },
    {
        "name": "computer_move",
        "description": "Move the pointer to screenshot pixels without clicking.",
        "inputSchema": {
            "type": "object",
            "properties": {"x": {"type": "integer"}, "y": {"type": "integer"}},
            "required": ["x", "y"],
            "additionalProperties": False,
        },
    },
    {
        "name": "computer_scroll",
        "description": "Scroll at screenshot pixels, then screenshot.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "x": {"type": "integer"},
                "y": {"type": "integer"},
                "scroll_x": {"type": "integer", "default": 0},
                "scroll_y": {"type": "integer", "default": 0},
            },
            "required": ["x", "y"],
            "additionalProperties": False,
        },
    },
    {
        "name": "computer_type",
        "description": "Type text via HID, then screenshot.",
        "inputSchema": {
            "type": "object",
            "properties": {"text": {"type": "string"}},
            "required": ["text"],
            "additionalProperties": False,
        },
    },
    {
        "name": "computer_keypress",
        "description": "Tap keys. Use PiKVM names: Enter, Escape, MetaLeft, KeyR, AltLeft.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "keys": {"type": "array", "items": {"type": "string"}},
            },
            "required": ["keys"],
            "additionalProperties": False,
        },
    },
    {
        "name": "computer_key_hold",
        "description": "Hold keys down (Mac Recovery). Pass hold_ms or call computer_key_release later. Auto-releases after 25s.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "keys": {"type": "array", "items": {"type": "string"}},
                "hold_ms": {"type": "integer"},
            },
            "required": ["keys"],
            "additionalProperties": False,
        },
    },
    {
        "name": "computer_key_release",
        "description": "Release held keys, then screenshot.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "keys": {"type": "array", "items": {"type": "string"}},
            },
            "additionalProperties": False,
        },
    },
    {
        "name": "computer_wait",
        "description": "Wait, then screenshot. Use during Recovery globe / installer.",
        "inputSchema": {
            "type": "object",
            "properties": {"seconds": {"type": "number", "default": 1}},
            "additionalProperties": False,
        },
    },
    {
        "name": "kvm_hid_mode",
        "description": "Switch mouse gadget: usb (absolute), usb_rel (relative, better in Mac Recovery).",
        "inputSchema": {
            "type": "object",
            "properties": {"mouse_output": {"type": "string"}},
            "required": ["mouse_output"],
            "additionalProperties": False,
        },
    },
    {
        "name": "kvm_atx",
        "description": "ATX power. This GLKVM currently reports ATX unwired; confirm=true required for actions.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "action": {"type": "string"},
                "confirm": {"type": "boolean", "default": False},
            },
            "required": ["action"],
            "additionalProperties": False,
        },
    },
]


class McpServer:
    def __init__(self, session: PlaneSession) -> None:
        self.session = session
        self.handlers: dict[str, Callable[..., Any]] = {
            "kvm_status": lambda: self.session.status(),
            "computer_screenshot": lambda preview=False: self.session.screenshot(preview=preview),
            "computer_click": lambda x, y, button="left": self.session.click(int(x), int(y), button),
            "computer_double_click": lambda x, y: self.session.double_click(int(x), int(y)),
            "computer_move": lambda x, y: self.session.move(int(x), int(y)),
            "computer_scroll": lambda x, y, scroll_x=0, scroll_y=0: self.session.scroll(
                int(x), int(y), int(scroll_x), int(scroll_y)
            ),
            "computer_type": lambda text: self.session.type_text(text),
            "computer_keypress": lambda keys: self.session.keypress(list(keys)),
            "computer_key_hold": lambda keys, hold_ms=None: self.session.key_hold(
                list(keys), hold_ms=int(hold_ms) if hold_ms is not None else None
            ),
            "computer_key_release": lambda keys=None: self.session.key_release(
                list(keys) if keys else None
            ),
            "computer_wait": lambda seconds=1: self.session.wait(float(seconds)),
            "kvm_hid_mode": lambda mouse_output: self.session.hid_mode(mouse_output),
            "kvm_atx": lambda action, confirm=False: self.session.atx(action, confirm=bool(confirm)),
        }

    def handle(self, message: dict[str, Any]) -> dict[str, Any] | None:
        method = message.get("method")
        msg_id = message.get("id")
        if method is None:
            return None
        if method == "initialize":
            requested = (message.get("params") or {}).get("protocolVersion")
            version = requested if requested in PROTOCOLS else PROTOCOLS[0]
            return _ok(
                msg_id,
                {
                    "protocolVersion": version,
                    "capabilities": {"tools": {}},
                    "serverInfo": {"name": "kvm-computer-plane", "version": "0.1.0"},
                    "instructions": INSTRUCTIONS,
                },
            )
        if method == "notifications/initialized" or method.startswith("notifications/"):
            return None
        if method == "ping":
            return _ok(msg_id, {})
        if method == "tools/list":
            return _ok(msg_id, {"tools": TOOLS})
        if method == "tools/call":
            params = message.get("params") or {}
            name = params.get("name")
            args = params.get("arguments") or {}
            handler = self.handlers.get(name)
            if handler is None:
                return _err(msg_id, -32602, f"unknown tool: {name}")
            try:
                result = handler(**args)
                return _ok(msg_id, {"content": [{"type": "text", "text": _render(result)}]})
            except TypeError as exc:
                return _ok(
                    msg_id,
                    {"content": [{"type": "text", "text": str(exc)}], "isError": True},
                )
            except KvmPlaneError as exc:
                return _ok(
                    msg_id,
                    {"content": [{"type": "text", "text": str(exc)}], "isError": True},
                )
        if msg_id is None:
            return None
        return _err(msg_id, -32601, f"unknown method: {method}")


def main() -> None:
    session = PlaneSession.from_env()
    server = McpServer(session)
    stdin = sys.stdin.buffer
    stdout = sys.stdout.buffer
    framing = ["line"]
    try:
        while True:
            msg = _read(stdin, framing)
            if msg is None:
                break
            reply = server.handle(msg)
            if reply is not None:
                _write(stdout, reply, framing[0])
    finally:
        session.computer.close()


def _render(value: Any) -> str:
    if isinstance(value, Screenshot):
        value = {
            "path": value.path,
            "width": value.width,
            "height": value.height,
            "mime": value.mime,
            "bytes": value.bytes_len,
            "hint": "read_file the path to see the screen",
        }
    return json.dumps(value, indent=2, default=str)


def _ok(msg_id: Any, result: Any) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": msg_id, "result": result}


def _err(msg_id: Any, code: int, message: str) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": msg_id, "error": {"code": code, "message": message}}


def _read(stdin, framing: list[str]) -> dict[str, Any] | None:
    """Read one JSON-RPC message; auto-detect newline (MCP spec) vs
    Content-Length (LSP) framing and remember it for replies."""
    line = stdin.readline()
    while line in {b"\r\n", b"\n"}:
        line = stdin.readline()
    if not line:
        return None
    if line.lstrip().startswith(b"{"):
        framing[0] = "line"
        return json.loads(line.decode("utf-8"))
    framing[0] = "headers"
    headers: dict[str, str] = {}
    while True:
        if line in {b"\r\n", b"\n"}:
            break
        key, value = line.decode("ascii", errors="replace").split(":", 1)
        headers[key.strip().lower()] = value.strip()
        line = stdin.readline()
        if not line:
            return None
    length = int(headers.get("content-length", "0"))
    if length <= 0:
        return None
    payload = stdin.read(length)
    return json.loads(payload.decode("utf-8"))


def _write(stdout, message: dict[str, Any], framing: str = "line") -> None:
    data = json.dumps(message).encode("utf-8")
    if framing == "headers":
        stdout.write(f"Content-Length: {len(data)}\r\n\r\n".encode("ascii") + data)
    else:
        stdout.write(data + b"\n")
    stdout.flush()
