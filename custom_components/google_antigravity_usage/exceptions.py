"""Exceptions for Google Antigravity Usage integration."""

from __future__ import annotations

from homeassistant.exceptions import HomeAssistantError


class GoogleAntigravityUsageError(HomeAssistantError):
    """Base exception for Antigravity Usage."""


class GoogleAntigravityUsageApiError(GoogleAntigravityUsageError):
    """Running `agy usage` failed or returned unusable output.

    `reason` is a config-flow error key: cannot_connect, command_failed,
    invalid_response or agy_error.
    """

    def __init__(self, message: str, reason: str = "command_failed") -> None:
        """Store the error key alongside the message."""
        super().__init__(message)
        self.reason = reason
