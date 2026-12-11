"""Constants for the DroidBridge Home Assistant integration."""

from __future__ import annotations

from homeassistant.const import Platform

DOMAIN = "droidbridge"
VERSION = "0.1.0"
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

WS_PATH = "/api/droidbridge/ws/{device_id}"
DEFAULT_CMD_TIMEOUT_S = 10.0
HEARTBEAT_INTERVAL_S = 30

TRANSPORT_LAN_ONLY = "lan_only"
TRANSPORT_REMOTE_AUTO = "remote_auto"
TRANSPORT_MODES: list[str] = [TRANSPORT_LAN_ONLY, TRANSPORT_REMOTE_AUTO]
