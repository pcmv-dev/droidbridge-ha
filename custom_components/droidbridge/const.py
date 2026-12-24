"""Constants for the DroidBridge Home Assistant integration."""

from __future__ import annotations

from homeassistant.const import Platform

DOMAIN = "droidbridge"
VERSION = "0.3.0"
PROTOCOL_VERSION = 1

PLATFORMS: list[Platform] = [
    Platform.SWITCH,
    Platform.NUMBER,
    Platform.SELECT,
    Platform.BUTTON,
    Platform.SENSOR,
    Platform.BINARY_SENSOR,
]

CONF_DEVICE_ID = "device_id"
CONF_DEVICE_NAME = "device_name"
CONF_TOKEN = "token"
CONF_EXPOSED_CONTROLS = "exposed_controls"

# Mapping from Android exposed_controls keys to HA entity unique_id suffixes
CONTROL_ENTITY_KEYS: dict[str, tuple[str, ...]] = {
    "screen": ("screen", "wake_launch_panel", "sleep_screen"),
    "blackout": ("blackout",),
    "keep_awake": ("keep_awake",),
    "auto_brightness": ("auto_brightness",),
    "dnd": ("dnd",),
    "brightness": ("brightness",),
    "media_volume": ("media_volume",),
    "screen_timeout": ("screen_timeout",),
    "app_launch": ("relaunch_pinned_app",),
    "transport_mode": ("transport_mode",),
}

WS_PATH = "/api/droidbridge/ws/{device_id}"
DEFAULT_CMD_TIMEOUT_S = 10.0
HEARTBEAT_INTERVAL_S = 30

TRANSPORT_LAN_ONLY = "lan_only"
TRANSPORT_REMOTE_AUTO = "remote_auto"
TRANSPORT_MODES: list[str] = [TRANSPORT_LAN_ONLY, TRANSPORT_REMOTE_AUTO]
