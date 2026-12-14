"""Optional use of an SSH Host device (the ssh_host integration).

Nothing is imported from ssh_host, so this integration also works without it.
"""

from __future__ import annotations

from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError

from .api import CommandRunner
from .exceptions import GoogleAntigravityUsageApiError

SSH_HOST_DOMAIN = "ssh_host"


def ssh_host_title(hass: HomeAssistant, entry_id: str) -> str:
    """Return the SSH Host entry's title, for labels and unique ids."""
    entry = hass.config_entries.async_get_entry(entry_id)
    return entry.title if entry else entry_id


def make_ssh_host_runner(hass: HomeAssistant, entry_id: str) -> CommandRunner:
    """Return a runner that executes commands on the given SSH Host entry."""

    async def run(command: str, timeout: float) -> tuple[int | None, bytes, bytes]:
        entry = hass.config_entries.async_get_entry(entry_id)
        if entry is None or entry.domain != SSH_HOST_DOMAIN:
            raise GoogleAntigravityUsageApiError(
                "The selected SSH host no longer exists", reason="cannot_connect"
            )
        if entry.state is not ConfigEntryState.LOADED:
            raise GoogleAntigravityUsageApiError(
                f"SSH host {entry.title} is not loaded", reason="cannot_connect"
            )
        try:
            result = await entry.runtime_data.async_run(command, timeout=timeout, encoding=None)
        except HomeAssistantError as err:
            raise GoogleAntigravityUsageApiError(
                f"SSH host {entry.title}: {err}", reason="cannot_connect"
            ) from err
        return result.exit_status, result.stdout, result.stderr

    return run
