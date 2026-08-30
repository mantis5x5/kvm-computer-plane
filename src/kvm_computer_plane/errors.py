class KvmPlaneError(RuntimeError):
    """Control-plane failure."""


class AuthError(KvmPlaneError):
    pass


class UnavailableError(KvmPlaneError):
    pass


class SnapshotFormatError(KvmPlaneError):
    pass


class ReadOnlyError(KvmPlaneError):
    pass
