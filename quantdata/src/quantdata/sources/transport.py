"""Injectable local fixture transport. No network implementation exists."""

from __future__ import annotations

from pathlib import Path
from typing import Protocol

from quantdata.constants import MAX_INPUT_BYTES
from quantdata.errors import QuantdataError
from quantdata import reasons


class FixtureTransport(Protocol):
    """Read exact stored fixture bytes from a local locator."""

    def read_bytes(self, locator: str) -> bytes:
        """Return the exact stored bytes for ``locator``."""


class LocalFileTransport:
    """Read a local filesystem path. Never opens sockets or remote URLs."""

    def read_bytes(self, locator: str) -> bytes:
        path = Path(locator)
        if not path.exists():
            raise QuantdataError(reasons.INPUT_MISSING, message="input path does not exist")
        if not path.is_file():
            raise QuantdataError(reasons.INPUT_NOT_FILE, message="input path is not a file")
        size = path.stat().st_size
        if size > MAX_INPUT_BYTES:
            raise QuantdataError(
                reasons.INPUT_OVERSIZE_BYTES,
                message="input exceeds 8 MiB bound",
            )
        try:
            data = path.read_bytes()
        except OSError as exc:
            raise QuantdataError(
                reasons.INPUT_UNREADABLE,
                message="input could not be read",
            ) from exc
        if len(data) > MAX_INPUT_BYTES:
            raise QuantdataError(
                reasons.INPUT_OVERSIZE_BYTES,
                message="input exceeds 8 MiB bound",
            )
        return data


class MemoryTransport:
    """In-memory fixture bytes for unit tests."""

    def __init__(self, payload: bytes) -> None:
        self._payload = payload

    def read_bytes(self, locator: str) -> bytes:  # noqa: ARG002
        if len(self._payload) > MAX_INPUT_BYTES:
            raise QuantdataError(
                reasons.INPUT_OVERSIZE_BYTES,
                message="input exceeds 8 MiB bound",
            )
        return self._payload
