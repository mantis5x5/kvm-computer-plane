"""Stdlib HTTPS client for the PiKVM / GLKVM JSON API."""

from __future__ import annotations

import json
import ssl
import urllib.error
import urllib.parse
import urllib.request
from typing import Any

from .errors import AuthError, KvmPlaneError, UnavailableError


class CometClient:
    def __init__(
        self,
        host: str,
        user: str,
        password: str,
        *,
        insecure: bool = True,
        timeout: float = 15.0,
    ) -> None:
        self.base_url = normalize_host(host)
        self.host_header = urllib.parse.urlparse(self.base_url).hostname or host
        self.user = user
        self.password = password
        self.timeout = timeout
        self.context = (
            ssl._create_unverified_context()
            if insecure and self.base_url.startswith("https://")
            else None
        )
        self.insecure = insecure

    def get_json(self, path: str, params: dict[str, Any] | None = None) -> Any:
        return parse_json(self.request("GET", path, params=params))

    def post_json(
        self,
        path: str,
        params: dict[str, Any] | None = None,
        body: bytes | str | None = None,
        content_type: str | None = None,
    ) -> Any:
        return parse_json(
            self.request(
                "POST",
                path,
                params=params,
                body=body,
                content_type=content_type,
            )
        )

    def request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        body: bytes | str | None = None,
        content_type: str | None = None,
    ) -> bytes:
        url = self.url(path, params)
        encoded: bytes | None = body.encode() if isinstance(body, str) else body
        headers = {
            "X-KVMD-User": self.user,
            "X-KVMD-Passwd": self.password,
            "User-Agent": "kvm-computer-plane/0.1",
        }
        if content_type:
            headers["Content-Type"] = content_type
        req = urllib.request.Request(url, data=encoded, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=self.timeout, context=self.context) as resp:
                return resp.read()
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode(errors="replace")
            message = f"{method} {url} failed: HTTP {exc.code}: {detail}"
            if exc.code in {401, 403}:
                raise AuthError(message) from exc
            if exc.code == 503:
                raise UnavailableError(message) from exc
            raise KvmPlaneError(message) from exc
        except urllib.error.URLError as exc:
            raise KvmPlaneError(f"{method} {url} failed: {exc.reason}") from exc

    def url(self, path: str, params: dict[str, Any] | None = None) -> str:
        clean = path if path.startswith("/") else f"/{path}"
        query = ""
        if params:
            query = "?" + urllib.parse.urlencode(clean_params(params), doseq=True)
        return f"{self.base_url}{clean}{query}"


def normalize_host(host: str) -> str:
    if not host:
        raise KvmPlaneError("host is required")
    if host.startswith(("http://", "https://")):
        return host.rstrip("/")
    return f"https://{host.rstrip('/')}"


def clean_params(params: dict[str, Any]) -> dict[str, str]:
    cleaned: dict[str, str] = {}
    for key, value in params.items():
        if value is None:
            continue
        if isinstance(value, bool):
            cleaned[key] = "1" if value else "0"
        else:
            cleaned[key] = str(value)
    return cleaned


def parse_json(data: bytes) -> Any:
    text = data.decode(errors="replace")
    try:
        parsed = json.loads(text)
    except json.JSONDecodeError as exc:
        raise KvmPlaneError(f"expected JSON, got: {text[:500]}") from exc
    if isinstance(parsed, dict) and parsed.get("ok") is False:
        raise KvmPlaneError(json.dumps(parsed, indent=2))
    if isinstance(parsed, dict) and "result" in parsed:
        return parsed["result"]
    return parsed
