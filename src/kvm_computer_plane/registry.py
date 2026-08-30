from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from .errors import KvmPlaneError


@dataclass(frozen=True)
class Target:
    id: str
    host: str
    label: str
    backend: str
    os_hint: str
    user: str
    aliases: tuple[str, ...]
    keymap: str
    snapshot_dir: Path


def load_registry(path: Path) -> list[Target]:
    text = path.read_text(encoding="utf-8")
    data = _parse_toml(text)
    rows = data.get("targets") or []
    if not rows:
        raise KvmPlaneError(f"no targets in {path}")
    targets: list[Target] = []
    for row in rows:
        aliases = tuple(row.get("aliases") or [])
        snap = Path(row.get("snapshot_dir") or f"/tmp/kvm-plane/{row['id']}")
        targets.append(
            Target(
                id=str(row["id"]),
                host=str(row["host"]),
                label=str(row.get("label") or row["id"]),
                backend=str(row.get("backend") or "glkvm"),
                os_hint=str(row.get("os_hint") or "mac"),
                user=str(row.get("user") or "admin"),
                aliases=aliases,
                keymap=str(row.get("keymap") or "en-us"),
                snapshot_dir=snap,
            )
        )
    return targets


def find_target(targets: list[Target], key: str) -> Target:
    for target in targets:
        if key in {target.id, target.host, *target.aliases}:
            return target
    raise KvmPlaneError(f"unknown target: {key}")


def resolve_password() -> str:
    env = os.environ.get("KVM_PLANE_PASSWORD")
    if env:
        return env
    file_path = os.environ.get("KVM_PLANE_PASSWORD_FILE")
    if file_path:
        path = Path(file_path).expanduser()
        return path.read_text(encoding="utf-8").strip()
    raise KvmPlaneError(
        "set KVM_PLANE_PASSWORD or KVM_PLANE_PASSWORD_FILE; do not put the password in git"
    )


def default_registry_path() -> Path:
    env = os.environ.get("KVM_PLANE_REGISTRY")
    if env:
        return Path(env).expanduser()
    return Path(__file__).resolve().parents[2] / "examples" / "registry.toml"


def _parse_toml(text: str) -> dict[str, Any]:
    try:
        import tomllib
    except ImportError as exc:  # pragma: no cover
        raise KvmPlaneError("tomllib is required") from exc
    return tomllib.loads(text)
