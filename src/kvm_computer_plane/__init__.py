"""CUA-shaped computer-use plane for GL.iNet GLKVM."""

from .audit import AuditLog
from .client import CometClient, build_ssl_context
from .computer import Computer, Screenshot
from .errors import (
    AtxDisabledError,
    AuthError,
    KvmPlaneError,
    ReadOnlyError,
    SnapshotFormatError,
    UnavailableError,
)
from .fake import FakeComputer
from .glkvm import GlkvmComputer
from .jpeg import jpeg_dimensions, stub_jpeg
from .mapping import map_norm_to_abs, map_pixel_to_abs
from .registry import Target, find_target, load_registry, resolve_password
from .session import PlaneSession

__version__ = "0.1.0"

__all__ = [
    "AtxDisabledError",
    "AuditLog",
    "AuthError",
    "CometClient",
    "build_ssl_context",
    "Computer",
    "FakeComputer",
    "GlkvmComputer",
    "KvmPlaneError",
    "PlaneSession",
    "ReadOnlyError",
    "Screenshot",
    "SnapshotFormatError",
    "Target",
    "UnavailableError",
    "find_target",
    "jpeg_dimensions",
    "load_registry",
    "map_norm_to_abs",
    "map_pixel_to_abs",
    "resolve_password",
    "stub_jpeg",
    "__version__",
]
