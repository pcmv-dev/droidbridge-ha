"""Authenticated WebSocket HTTP endpoint for DroidBridge Android clients."""

from __future__ import annotations

import logging

from aiohttp import web

from homeassistant.components.http import HomeAssistantView
from homeassistant.core import HomeAssistant

from .config_flow import normalize_device_id
from .const import DOMAIN, WS_PATH
from .coordinator import DroidBridgeCoordinator

_LOGGER = logging.getLogger(__name__)


def extract_bearer_token(request: web.Request) -> str | None:
    """Extract bearer token from Authorization or X-DroidBridge-Token header."""
    auth_header = request.headers.get("Authorization", "").strip()
    if auth_header.lower().startswith("bearer "):
        token = auth_header[7:].strip()
        if token:
            return token
    alt_token = request.headers.get("X-DroidBridge-Token", "").strip()
    return alt_token or None


class DroidBridgeWebSocketView(HomeAssistantView):
    """WebSocket view accepting connections from paired DroidBridge devices."""

    url = WS_PATH
    name = "api:droidbridge:ws"
    requires_auth = False

    def __init__(self, hass: HomeAssistant) -> None:
        self._hass = hass

    async def get(self, request: web.Request, device_id: str) -> web.StreamResponse:
        """Upgrade an authenticated Android client connection to WebSocket."""
        norm_id = normalize_device_id(device_id)
        domain_data = self._hass.data.get(DOMAIN, {})
        by_device: dict[str, DroidBridgeCoordinator] = domain_data.get("by_device_id", {})
        coordinator = by_device.get(norm_id)
        if coordinator is None:
            _LOGGER.warning("Rejected DroidBridge WebSocket for unknown device_id=%s", norm_id)
            return web.Response(status=404, text="Unknown DroidBridge device")

        token = extract_bearer_token(request)
        if not coordinator.verify_token(token):
            _LOGGER.warning("Rejected DroidBridge WebSocket auth for device_id=%s", norm_id)
            return web.Response(status=401, text="Unauthorized")

        ws = web.WebSocketResponse(heartbeat=30.0)
        await ws.prepare(request)
        await coordinator.async_handle_websocket(ws)
        return ws
