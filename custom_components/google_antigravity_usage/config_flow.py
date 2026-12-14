"""Config flow for Google Antigravity Usage."""

from __future__ import annotations

import logging
import os
from typing import Any

import voluptuous as vol
from homeassistant.config_entries import (
    ConfigEntry,
    ConfigFlow,
    ConfigFlowResult,
    OptionsFlow,
)
from homeassistant.core import HomeAssistant, callback
from homeassistant.data_entry_flow import section
from homeassistant.helpers import issue_registry as ir
from homeassistant.helpers.selector import (
    ConfigEntrySelector,
    ConfigEntrySelectorConfig,
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    TextSelector,
)

from .api import GoogleAntigravityUsageApiClient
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
    DEFAULT_SSH_KEY,
    DOMAIN,
    ISSUE_TRANSPORT_REQUIRED,
    MIN_SCAN_INTERVAL,
)
from .exceptions import GoogleAntigravityUsageApiError

_LOGGER = logging.getLogger(__name__)

TRANSPORT_KEYS = (
    CONF_SSH_HOST_ENTRY,
    CONF_HOST,
    CONF_PORT,
    CONF_USERNAME,
    CONF_SSH_KEY,
    CONF_COMMAND,
)
# Collapsed section with the integration's own SSH settings, used when no SSH
# Host device is selected. Stored flat in the entry data.
SECTION_SSH_MANUAL = "ssh_manual"


def _schema(defaults: dict[str, Any]) -> vol.Schema:
    """Build the transport form."""

    def _optional(key: str) -> vol.Optional:
        value = defaults.get(key)
        if value in (None, ""):
            return vol.Optional(key)
        return vol.Optional(key, description={"suggested_value": value})

    manual = vol.Schema(
        {
            _optional(CONF_HOST): TextSelector(),
            vol.Required(CONF_PORT, default=int(defaults.get(CONF_PORT) or DEFAULT_PORT)): vol.All(
                vol.Coerce(int), vol.Range(min=1, max=65535)
            ),
            _optional(CONF_USERNAME): TextSelector(),
            _optional(CONF_SSH_KEY): TextSelector(),
        }
    )
    return vol.Schema(
        {
            _optional(CONF_SSH_HOST_ENTRY): ConfigEntrySelector(
                ConfigEntrySelectorConfig(integration="ssh_host")
            ),
            vol.Required(SECTION_SSH_MANUAL): section(manual, {"collapsed": True}),
            vol.Required(
                CONF_COMMAND, default=defaults.get(CONF_COMMAND) or DEFAULT_COMMAND
            ): TextSelector(),
        }
    )


def _clean(user_input: dict[str, Any]) -> dict[str, Any]:
    """Flatten the manual section, strip text fields and drop empty optional values."""
    user_input = {**user_input, **(user_input.get(SECTION_SSH_MANUAL) or {})}
    data: dict[str, Any] = {}
    for key in TRANSPORT_KEYS:
        value = user_input.get(key)
        if isinstance(value, str):
            value = value.strip()
        if value not in (None, ""):
            data[key] = value
    return data


async def _validate(hass: HomeAssistant, data: dict[str, Any]) -> str | None:
    """Run the command once; return a config-flow error key on failure."""
    from . import build_transport

    client = GoogleAntigravityUsageApiClient(build_transport(hass, data))
    try:
        await client.async_fetch_usage()
    except GoogleAntigravityUsageApiError as err:
        _LOGGER.warning("Antigravity usage command failed: %s", err)
        return err.reason
    except Exception:
        _LOGGER.exception("Unexpected error running the Antigravity usage command")
        return "unknown"
    return None


def _label(hass: HomeAssistant, data: dict[str, Any]) -> str:
    if entry_id := data.get(CONF_SSH_HOST_ENTRY):
        from .ssh_host_bridge import ssh_host_title

        return ssh_host_title(hass, entry_id)
    host = data.get(CONF_HOST)
    if not host:
        return "local"
    user = data.get(CONF_USERNAME)
    return f"{user}@{host}" if user else host


class GoogleAntigravityUsageConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Google Antigravity Usage."""

    VERSION = 3

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> GoogleAntigravityUsageOptionsFlow:
        """Get the options flow for this handler."""
        return GoogleAntigravityUsageOptionsFlow()

    def _defaults(self) -> dict[str, Any]:
        key = self.hass.config.path(DEFAULT_SSH_KEY)
        return {CONF_SSH_KEY: key} if os.path.isfile(key) else {}

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Configure where `agy usage --json` runs."""
        errors: dict[str, str] = {}
        defaults = self._defaults()
        if user_input is not None:
            data = _clean(user_input)
            defaults = data
            unique = (
                f"ssh_host:{data[CONF_SSH_HOST_ENTRY]}"
                if data.get(CONF_SSH_HOST_ENTRY)
                else f"{_label(self.hass, data)}:{data.get(CONF_PORT, DEFAULT_PORT)}"
            )
            await self.async_set_unique_id(unique)
            self._abort_if_unique_id_configured()
            if error := await _validate(self.hass, data):
                errors["base"] = error
            else:
                return self.async_create_entry(
                    title=f"Google Antigravity ({_label(self.hass, data)})", data=data
                )

        return self.async_show_form(step_id="user", data_schema=_schema(defaults), errors=errors)

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Change where `agy usage --json` runs."""
        entry = self._get_reconfigure_entry()
        errors: dict[str, str] = {}
        defaults = {**self._defaults(), **entry.data}
        if user_input is not None:
            data = _clean(user_input)
            defaults = data
            if error := await _validate(self.hass, data):
                errors["base"] = error
            else:
                ir.async_delete_issue(
                    self.hass, DOMAIN, f"{ISSUE_TRANSPORT_REQUIRED}_{entry.entry_id}"
                )
                merged = {
                    key: value for key, value in entry.data.items() if key not in TRANSPORT_KEYS
                }
                return self.async_update_and_abort(entry, data={**merged, **data})

        return self.async_show_form(
            step_id="reconfigure",
            data_schema=_schema(defaults),
            errors=errors,
            description_placeholders={"name": entry.title},
        )


class GoogleAntigravityUsageOptionsFlow(OptionsFlow):
    """Handle options for Google Antigravity Usage."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Manage integration options."""
        if user_input is not None:
            return self.async_create_entry(title="", data=user_input)

        current_interval = self.config_entry.options.get(CONF_SCAN_INTERVAL, DEFAULT_SCAN_INTERVAL)

        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_SCAN_INTERVAL,
                        default=current_interval,
                    ): NumberSelector(
                        NumberSelectorConfig(
                            min=MIN_SCAN_INTERVAL,
                            mode=NumberSelectorMode.BOX,
                            step=60,
                        )
                    ),
                }
            ),
        )
