"""Read Antigravity quotas from the official CLI (`agy usage --json`).

The command runs locally or on another host through the system `ssh` client.
The integration never handles Antigravity credentials: the CLI on the target
host is signed in and talks to Google itself.
"""

from __future__ import annotations

import asyncio
import json
import logging
import shlex
from collections.abc import Awaitable, Callable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

try:
    from homeassistant.util import dt as dt_util
    from homeassistant.util import slugify
except ImportError:  # pragma: no cover - allows use outside Home Assistant
    import re

    class dt_util:  # type: ignore[no-redef]
        @staticmethod
        def parse_datetime(val: str) -> datetime | None:
            try:
                return datetime.fromisoformat(val.replace("Z", "+00:00"))
            except (TypeError, ValueError):
                return None

    def slugify(value: str, separator: str = "_") -> str:  # type: ignore[no-redef]
        value = re.sub(r"[^\w\s-]", "", value.lower()).strip()
        return re.sub(r"[-\s]+", separator, value)


from .const import (
    COMMAND_TIMEOUT,
    DEFAULT_COMMAND,
    DEFAULT_PORT,
    WINDOW_5H_SECONDS,
    WINDOW_WEEKLY_SECONDS,
)
from .exceptions import GoogleAntigravityUsageApiError

_LOGGER = logging.getLogger(__name__)

SSH_CONNECTION_ERROR = 255

# Runs a command on an SSH Host device; returns (exit status, stdout, stderr).
CommandRunner = Callable[[str, float], Awaitable[tuple[int | None, bytes, bytes]]]


def _round_to_minute(iso_str: str | None) -> str | None:
    """Round an ISO timestamp to the nearest minute to suppress sub-minute jitter."""
    if not iso_str:
        return iso_str
    try:
        dt = dt_util.parse_datetime(iso_str)
        if dt is None:
            return iso_str
        remainder = dt.second + dt.microsecond / 1_000_000
        dt = dt.replace(second=0, microsecond=0)
        if remainder >= 30:
            dt += timedelta(minutes=1)
        return dt.isoformat()
    except (ValueError, TypeError):
        return iso_str


@dataclass(frozen=True, kw_only=True)
class CommandTransport:
    """Where and how to run the usage command."""

    command: str = DEFAULT_COMMAND
    host: str | None = None
    port: int = DEFAULT_PORT
    username: str | None = None
    ssh_key: str | None = None
    known_hosts: str | None = None
    # Set when an SSH Host device runs the command; host and key are then unused.
    runner: CommandRunner | None = None
    runner_label: str | None = None

    def argv(self) -> list[str]:
        """Build the argument vector; an empty host runs the command locally."""
        if not self.host:
            return shlex.split(self.command)
        argv = [
            "ssh",
            "-o",
            "BatchMode=yes",
            "-o",
            "ConnectTimeout=15",
            "-o",
            "ServerAliveInterval=10",
            "-o",
            "ServerAliveCountMax=3",
            "-o",
            "ControlMaster=no",
            "-p",
            str(self.port),
        ]
        if self.known_hosts:
            argv += [
                "-o",
                f"UserKnownHostsFile={self.known_hosts}",
                "-o",
                "StrictHostKeyChecking=accept-new",
            ]
        if self.ssh_key:
            argv += ["-i", self.ssh_key, "-o", "IdentitiesOnly=yes"]
        if self.username:
            argv += ["-l", self.username]
        # ssh joins the remote arguments into one string for the login shell.
        return [*argv, "--", self.host, self.command]

    @property
    def label(self) -> str:
        """Human-readable target, e.g. user@host or local."""
        if self.runner is not None:
            return self.runner_label or "SSH host"
        if not self.host:
            return "local"
        return f"{self.username}@{self.host}" if self.username else self.host


class GoogleAntigravityUsageApiClient:
    """Run `agy usage --json` and normalize its quota buckets."""

    def __init__(self, transport: CommandTransport) -> None:
        """Initialize the client."""
        self.transport = transport

    async def async_run(self) -> dict[str, Any]:
        """Run the command and return the parsed JSON document."""
        if self.transport.runner is not None:
            returncode, stdout, stderr = await self.transport.runner(
                self.transport.command, COMMAND_TIMEOUT
            )
            return self._parse(returncode, stdout, stderr)
        argv = self.transport.argv()
        try:
            proc = await asyncio.create_subprocess_exec(
                *argv,
                stdin=asyncio.subprocess.DEVNULL,
                stdout=asyncio.subprocess.PIPE,
                stderr=asyncio.subprocess.PIPE,
            )
        except FileNotFoundError as err:
            raise GoogleAntigravityUsageApiError(
                f"Command not found: {argv[0]}", reason="command_failed"
            ) from err
        try:
            stdout, stderr = await asyncio.wait_for(proc.communicate(), COMMAND_TIMEOUT)
        except TimeoutError as err:
            proc.kill()
            await proc.wait()
            raise GoogleAntigravityUsageApiError(
                f"`{self.transport.command}` on {self.transport.label} timed out",
                reason="cannot_connect",
            ) from err

        return self._parse(proc.returncode, stdout, stderr)

    def _parse(self, returncode: int | None, stdout: bytes, stderr: bytes) -> dict[str, Any]:
        """Check the exit status and parse the JSON document."""
        error_text = stderr.decode(errors="replace").strip()[-500:]
        if returncode != 0:
            reason = (
                "cannot_connect"
                if self.transport.host and returncode == SSH_CONNECTION_ERROR
                else "command_failed"
            )
            raise GoogleAntigravityUsageApiError(
                f"`{self.transport.command}` on {self.transport.label} exited with "
                f"{returncode}: {error_text}",
                reason=reason,
            )

        try:
            document = json.loads(stdout)
        except json.JSONDecodeError as err:
            raise GoogleAntigravityUsageApiError(
                f"`{self.transport.command}` did not print JSON", reason="invalid_response"
            ) from err
        if not isinstance(document, dict):
            raise GoogleAntigravityUsageApiError(
                "Unexpected JSON document", reason="invalid_response"
            )
        if document.get("status") != "SUCCESS":
            raise GoogleAntigravityUsageApiError(
                f"agy reported status {document.get('status')!r}: "
                f"{str(document.get('response') or error_text)[:300]}",
                reason="agy_error",
            )
        return document

    async def async_fetch_usage(self) -> dict[str, Any]:
        """Fetch and normalize quota data."""
        document = await self.async_run()
        data = (document.get("command") or {}).get("data")
        if not isinstance(data, dict):
            raise GoogleAntigravityUsageApiError(
                "agy usage returned no quota data", reason="invalid_response"
            )
        return parse_usage(data)


def parse_usage(data: dict[str, Any], now: datetime | None = None) -> dict[str, Any]:
    """Turn `agy usage --json` command data into per-bucket sensor data."""
    now = now or datetime.now(UTC)
    buckets: dict[str, dict[str, Any]] = {}

    for group in data.get("groups") or []:
        if not isinstance(group, dict):
            continue
        group_name = group.get("name", "Default")
        group_desc = group.get("description")

        for raw_b in group.get("buckets") or []:
            if not isinstance(raw_b, dict):
                continue
            bucket_id = raw_b.get("id")
            if not bucket_id:
                continue

            window = raw_b.get("window", "")
            reset_time_raw = raw_b.get("reset_time")
            reset_time = _round_to_minute(reset_time_raw)
            rem_fraction = raw_b.get("remaining_fraction")

            percent_rem: float | None = None
            percent_used: float | None = None
            if rem_fraction is not None:
                try:
                    rem_f = float(rem_fraction)
                    percent_rem = round(rem_f * 100, 1)
                    percent_used = round(max(0.0, (1.0 - rem_f) * 100), 1)
                except (ValueError, TypeError):
                    pass

            window_seconds = {"5h": WINDOW_5H_SECONDS, "weekly": WINDOW_WEEKLY_SECONDS}.get(window)
            pace = None
            if window_seconds and reset_time_raw and percent_used is not None:
                reset_dt = dt_util.parse_datetime(reset_time_raw)
                if reset_dt is not None:
                    elapsed = window_seconds - (reset_dt - now).total_seconds()
                    pace = round(percent_used - elapsed / window_seconds * 100, 1)
            elif window_seconds and not reset_time_raw and percent_used == 0.0:
                pace = 0.0

            key = slugify(bucket_id, separator="_")
            buckets[key] = {
                "bucket_id": bucket_id,
                "key": key,
                "display_name": raw_b.get("name", bucket_id),
                "group_name": group_name,
                "group_description": group_desc,
                "window": window,
                "window_seconds": window_seconds,
                "reset_time": reset_time,
                "reset_time_raw": reset_time_raw,
                "remaining_fraction": rem_fraction,
                "percent_remaining": percent_rem,
                "percent_used": percent_used,
                "pace": pace,
                "description": raw_b.get("description"),
            }

    return {"description": data.get("description"), "buckets": buckets}
