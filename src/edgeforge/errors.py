class EdgeForgeError(ValueError):
    """A user-facing error containing no host paths or runtime exception details."""


class RuntimeUnavailableError(EdgeForgeError):
    """The optional native runtime or requested CPU provider is unavailable."""


class RuntimeExecutionError(EdgeForgeError):
    """Native model loading/execution failed or violated the tensor contract."""
