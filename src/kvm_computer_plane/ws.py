"""Minimal RFC 6455 client used to wake the GLKVM on-demand encoder."""

from __future__ import annotations

import base64
import os
import socket
import ssl
import struct
from typing import Mapping


class WebSocketError(RuntimeError):
    pass


class WebSocketClient:
    def __init__(self, sock: ssl.SSLSocket | socket.socket, leftover: bytes = b"") -> None:
        self._sock = sock
        self._buf = bytearray(leftover)

    def recv(self, timeout: float | None = None) -> bytes | str | None:
        self._sock.settimeout(timeout)
        try:
            header = self._readexact(2)
        except TimeoutError:
            return None
        except OSError:
            return None
        if not header:
            return None
        opcode = header[0] & 0x0F
        length = header[1] & 0x7F
        if length == 126:
            length = struct.unpack(">H", self._readexact(2))[0]
        elif length == 127:
            length = struct.unpack(">Q", self._readexact(8))[0]
        payload = self._readexact(length) if length else b""
        if opcode == 0x8:
            return None
        if opcode == 0x9:
            self._send_frame(0xA, payload)
            return self.recv(timeout=timeout)
        if opcode == 0x1:
            return payload.decode("utf-8", errors="replace")
        return payload

    def close(self) -> None:
        try:
            self._send_frame(0x8, b"")
        except OSError:
            pass
        try:
            self._sock.close()
        except OSError:
            pass

    def _send_frame(self, opcode: int, payload: bytes) -> None:
        mask = os.urandom(4)
        header = bytearray()
        header.append(0x80 | opcode)
        n = len(payload)
        if n < 126:
            header.append(0x80 | n)
        elif n < 65536:
            header.append(0x80 | 126)
            header.extend(struct.pack(">H", n))
        else:
            header.append(0x80 | 127)
            header.extend(struct.pack(">Q", n))
        header.extend(mask)
        masked = bytes(b ^ mask[i % 4] for i, b in enumerate(payload))
        self._sock.sendall(header + masked)

    def _readexact(self, n: int) -> bytes:
        while len(self._buf) < n:
            chunk = self._sock.recv(max(n - len(self._buf), 4096))
            if not chunk:
                raise WebSocketError("websocket closed")
            self._buf.extend(chunk)
        data = bytes(self._buf[:n])
        del self._buf[:n]
        return data


def connect_wss(
    host: str,
    path: str,
    headers: Mapping[str, str],
    *,
    insecure: bool = True,
    ssl_context: ssl.SSLContext | None = None,
    timeout: float = 10.0,
) -> WebSocketClient:
    key = base64.b64encode(os.urandom(16)).decode("ascii")
    extra = "".join(f"{k}: {v}\r\n" for k, v in headers.items())
    request = (
        f"GET {path} HTTP/1.1\r\n"
        f"Host: {host}\r\n"
        "Upgrade: websocket\r\n"
        "Connection: Upgrade\r\n"
        f"Sec-WebSocket-Key: {key}\r\n"
        "Sec-WebSocket-Version: 13\r\n"
        f"{extra}"
        "\r\n"
    ).encode("ascii")

    raw = socket.create_connection((host, 443), timeout=timeout)
    ctx = ssl_context or (
        ssl._create_unverified_context() if insecure else ssl.create_default_context()
    )
    sock = ctx.wrap_socket(raw, server_hostname=host)
    sock.sendall(request)
    buf = b""
    while b"\r\n\r\n" not in buf:
        chunk = sock.recv(4096)
        if not chunk:
            sock.close()
            raise WebSocketError("websocket handshake closed")
        buf += chunk
    head, rest = buf.split(b"\r\n\r\n", 1)
    status_line = head.split(b"\r\n", 1)[0].decode("ascii", errors="replace")
    if "101" not in status_line:
        sock.close()
        raise WebSocketError(f"websocket handshake failed: {status_line}")
    return WebSocketClient(sock, leftover=rest)


