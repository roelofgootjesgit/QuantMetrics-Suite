"""Fail-closed validation errors with stable reason codes."""

from __future__ import annotations


class QuantdataError(Exception):
    """Base error that carries one or more stable reason codes."""

    def __init__(self, *reason_codes: str, message: str = "") -> None:
        codes = tuple(code for code in reason_codes if code)
        if not codes:
            raise ValueError("QuantdataError requires at least one reason code")
        self.reason_codes = codes
        self.message = message or codes[0]
        super().__init__(self.message)
