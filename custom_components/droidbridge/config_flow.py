"""Config flow and options flow for DroidBridge."""

from __future__ import annotations

import re
import secrets
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.core import callback

from .const import CONF_DEVICE_ID, CONF_DEVICE_NAME, CONF_TOKEN, DOMAIN


def normalize_device_id(raw: str) -> str:
    """Normalize a device identifier to lowercase alphanumeric and underscores."""
    return re.sub(r"[^a-z0-9_]", "_", raw.strip().lower()).strip("_")


def generate_device_token() -> str:
    """Generate a URL-safe random bearer token for pairing an Android device."""
    return secrets.token_urlsafe(24)


class DroidBridgeConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for DroidBridge."""

    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}

        if user_input is not None:
            device_id = normalize_device_id(str(user_input.get(CONF_DEVICE_ID, "")))
            token = str(user_input.get(CONF_TOKEN, "")).strip()
            device_name = str(user_input.get(CONF_DEVICE_NAME, "")).strip()

            if not device_id:
                errors[CONF_DEVICE_ID] = "invalid_device_id"
            elif len(token) < 12:
                errors[CONF_TOKEN] = "invalid_token"
            else:
                friendly_name = device_name or f"DroidBridge ({device_id})"
                await self.async_set_unique_id(f"{DOMAIN}_{device_id}")
                self._abort_if_unique_id_configured()
                return self.async_create_entry(
                    title=friendly_name,
                    data={
                        CONF_DEVICE_ID: device_id,
                        CONF_DEVICE_NAME: friendly_name,
                        CONF_TOKEN: token,
                    },
                )

        default_token = generate_device_token()
        schema = vol.Schema(
            {
                vol.Required(CONF_DEVICE_ID, default="tab_a9_plus"): str,
                vol.Optional(CONF_DEVICE_NAME, default="Galaxy Tab A9+"): str,
                vol.Required(CONF_TOKEN, default=default_token): str,
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return DroidBridgeOptionsFlow(config_entry)


class DroidBridgeOptionsFlow(OptionsFlow):
    """Allow renaming a paired DroidBridge device or rotating its token."""

    def __init__(self, config_entry: ConfigEntry) -> None:
        self._config_entry = config_entry

    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        current_name = str(self._config_entry.data.get(CONF_DEVICE_NAME) or self._config_entry.title)
        current_token = str(self._config_entry.data.get(CONF_TOKEN) or "")

        if user_input is not None:
            device_name = str(user_input.get(CONF_DEVICE_NAME, "")).strip() or current_name
            token = str(user_input.get(CONF_TOKEN, "")).strip()
            if len(token) < 12:
                errors[CONF_TOKEN] = "invalid_token"
            else:
                updated_data = {
                    **self._config_entry.data,
                    CONF_DEVICE_NAME: device_name,
                    CONF_TOKEN: token,
                }
                self.hass.config_entries.async_update_entry(
                    self._config_entry,
                    title=device_name,
                    data=updated_data,
                )
                return self.async_create_entry(title="", data={})

        schema = vol.Schema(
            {
                vol.Required(CONF_DEVICE_NAME, default=current_name): str,
                vol.Required(CONF_TOKEN, default=current_token): str,
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema, errors=errors)
