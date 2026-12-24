"""Config flow and options flow for DroidBridge."""

from __future__ import annotations

import re
import secrets
from typing import Any
from urllib.parse import urlencode

import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.network import get_url

from .const import CONF_DEVICE_ID, CONF_DEVICE_NAME, CONF_TOKEN, DOMAIN


def normalize_device_id(raw: str) -> str:
    """Normalize a device identifier to lowercase alphanumeric and underscores."""
    return re.sub(r"[^a-z0-9_]", "_", raw.strip().lower()).strip("_")


def generate_device_token() -> str:
    """Generate a URL-safe random bearer token for pairing an Android device."""
    return secrets.token_urlsafe(24)


def build_pairing_uri(hass: HomeAssistant, device_id: str, token: str) -> str:
    """Build a droidbridge://pair URI using Home Assistant's configured URLs."""
    params: dict[str, str] = {"device_id": device_id, "token": token}
    try:
        local_url = get_url(hass, allow_external=False)
        if local_url:
            params["local_url"] = local_url.rstrip("/")
    except Exception:  # noqa: BLE001
        pass
    try:
        remote_url = get_url(hass, allow_external=True, prefer_external=True)
        if remote_url and remote_url.rstrip("/") != params.get("local_url"):
            params["remote_url"] = remote_url.rstrip("/")
    except Exception:  # noqa: BLE001
        pass
    return f"droidbridge://pair?{urlencode(params)}"


def render_qr_markdown(uri: str) -> str:
    """Render a scannable SVG data-URI QR code in Markdown, or empty string if unavailable."""
    try:
        import segno  # type: ignore[import-not-found]
    except ImportError:
        return ""
    data_uri = segno.make(uri).svg_data_uri(scale=6, dark="#000000", light="#ffffff")
    return f"![DroidBridge Pairing QR Code]({data_uri})"


class DroidBridgeConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for DroidBridge."""

    VERSION = 1

    def __init__(self) -> None:
        self._pending_device_id: str = ""
        self._pending_name: str = ""
        self._pending_token: str = ""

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
                self._pending_device_id = device_id
                self._pending_name = friendly_name
                self._pending_token = token
                return await self.async_step_pair()

        default_token = generate_device_token()
        schema = vol.Schema(
            {
                vol.Required(CONF_DEVICE_ID): str,
                vol.Optional(CONF_DEVICE_NAME, default=""): str,
                vol.Required(CONF_TOKEN, default=default_token): str,
            }
        )
        return self.async_show_form(step_id="user", data_schema=schema, errors=errors)

    async def async_step_pair(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Show a QR code and pairing URI before creating the config entry."""
        if user_input is not None:
            return self.async_create_entry(
                title=self._pending_name,
                data={
                    CONF_DEVICE_ID: self._pending_device_id,
                    CONF_DEVICE_NAME: self._pending_name,
                    CONF_TOKEN: self._pending_token,
                },
            )

        uri = build_pairing_uri(self.hass, self._pending_device_id, self._pending_token)
        return self.async_show_form(
            step_id="pair",
            data_schema=vol.Schema({}),
            description_placeholders={
                "device_name": self._pending_name,
                "qr_code": render_qr_markdown(uri),
                "pairing_uri": uri,
            },
        )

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

        current_device_id = str(self._config_entry.data.get(CONF_DEVICE_ID) or "")
        uri = build_pairing_uri(self.hass, current_device_id, current_token)
        schema = vol.Schema(
            {
                vol.Required(CONF_DEVICE_NAME, default=current_name): str,
                vol.Required(CONF_TOKEN, default=current_token): str,
            }
        )
        return self.async_show_form(
            step_id="init",
            data_schema=schema,
            errors=errors,
            description_placeholders={
                "qr_code": render_qr_markdown(uri),
                "pairing_uri": uri,
            },
        )
