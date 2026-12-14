"""Google Antigravity Usage integration for Home Assistant."""

from __future__ import annotations

import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import Platform
from homeassistant.core import HomeAssistant
from homeassistant.helpers import issue_registry as ir

from .api import CommandTransport, GoogleAntigravityUsageApiClient
from .const import (
    CONF_COMMAND,
    CONF_HOST,
    CONF_PORT,
    CONF_SCAN_INTERVAL,
    CONF_SSH_HOST_ENTRY,
    CONF_SSH_KEY,
    CONF_USERNAME,
    DEFAULT_COMMAND,
    DEFAULT_PORT,
    DEFAULT_SCAN_INTERVAL,
    DOMAIN,
    ISSUE_TRANSPORT_REQUIRED,
    KNOWN_HOSTS_FILE,
    LEGACY_OAUTH_KEYS,
)
from .coordinator import GoogleAntigravityUsageCoordinator
from .ssh_host_bridge import make_ssh_host_runner, ssh_host_title

_LOGGER = logging.getLogger(__name__)

PLATFORMS = [Platform.SENSOR]


def build_transport(hass: HomeAssistant, data: dict) -> CommandTransport:
    """Build the command transport from config entry data."""
    if entry_id := data.get(CONF_SSH_HOST_ENTRY):
        return CommandTransport(
            command=data.get(CONF_COMMAND) or DEFAULT_COMMAND,
            runner=make_ssh_host_runner(hass, entry_id),
            runner_label=ssh_host_title(hass, entry_id),
        )
    return CommandTransport(
        command=data.get(CONF_COMMAND) or DEFAULT_COMMAND,
        host=data.get(CONF_HOST) or None,
        port=int(data.get(CONF_PORT) or DEFAULT_PORT),
        username=data.get(CONF_USERNAME) or None,
        ssh_key=data.get(CONF_SSH_KEY) or None,
        known_hosts=hass.config.path(KNOWN_HOSTS_FILE),
    )


async def async_migrate_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Migrate entries to the agy CLI transport.

    Version 3 replaced the OAuth client, which used the Antigravity CLI's OAuth
    credentials against Google's internal API, with running `agy usage --json`.
    Drop the stored tokens and ask the user to configure where the CLI runs.
    Account name, email and tier stay, so device and entity IDs are kept.
    """
    if entry.version >= 3:
        return True

    data = {key: value for key, value in entry.data.items() if key not in LEGACY_OAUTH_KEYS}
    data.setdefault(CONF_COMMAND, DEFAULT_COMMAND)
    hass.config_entries.async_update_entry(entry, data=data, version=3)
    ir.async_create_issue(
        hass,
        DOMAIN,
        f"{ISSUE_TRANSPORT_REQUIRED}_{entry.entry_id}",
        is_fixable=False,
        severity=ir.IssueSeverity.WARNING,
        translation_key=ISSUE_TRANSPORT_REQUIRED,
        translation_placeholders={"name": entry.title},
    )
    _LOGGER.warning(
        "Removed the Antigravity OAuth tokens from %s; reconfigure it to run `agy usage --json`",
        entry.title,
    )
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up Google Antigravity Usage from a config entry."""
    client = GoogleAntigravityUsageApiClient(build_transport(hass, dict(entry.data)))

    scan_interval = entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)
    coordinator = GoogleAntigravityUsageCoordinator(
        hass=hass,
        entry=entry,
        client=client,
        update_interval_seconds=scan_interval,
    )

    hass.data.setdefault(DOMAIN, {})[entry.entry_id] = {
        "client": client,
        "coordinator": coordinator,
    }

    if coordinator.data is None:
        coordinator.last_update_success = False
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    entry.async_on_unload(entry.add_update_listener(_async_update_listener))
    entry.async_create_background_task(
        hass, coordinator.async_refresh(), "google_antigravity_usage_first_refresh"
    )
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        hass.data[DOMAIN].pop(entry.entry_id, None)
    return unload_ok


async def _async_update_listener(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Reload after options or reconfiguration changes."""
    await hass.config_entries.async_reload(entry.entry_id)
