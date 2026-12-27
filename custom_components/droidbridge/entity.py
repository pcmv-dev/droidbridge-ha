"""Shared base entity for DroidBridge platforms."""

from __future__ import annotations

from typing import Any

from homeassistant.core import callback
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity import Entity

from . import build_device_info
from .const import DOMAIN
from .coordinator import DroidBridgeCommandError, DroidBridgeCoordinator


class DroidBridgeEntity(Entity):
    """Base entity that subscribes to DroidBridge coordinator updates."""

    _attr_has_entity_name = True
    _attr_should_poll = False

    def __init__(
        self,
        coordinator: DroidBridgeCoordinator,
        key: str,
        name: str,
        *,
        always_available: bool = False,
    ) -> None:
        self.coordinator = coordinator
        self._key = key
        self._always_available = always_available
        self._attr_name = name
        self._attr_unique_id = f"{DOMAIN}_{coordinator.device_id}_{key}"

    @property
    def device_info(self) -> DeviceInfo:
        """Return device metadata, reflecting updates received in hello frames."""
        return build_device_info(self.coordinator)

    @property
    def available(self) -> bool:
        """Return True if the device is connected or this entity reports offline state."""
        return True if self._always_available else self.coordinator.online

    async def async_added_to_hass(self) -> None:
        self.async_on_remove(self.coordinator.async_add_listener(self._handle_coordinator_update))

    @callback
    def _handle_coordinator_update(self) -> None:
        self.async_write_ha_state()

    async def _async_send(self, action: str, params: dict[str, Any] | None = None) -> None:
        ack = await self.coordinator.async_send_command(action, params)
        if not ack.get("ok"):
            raise DroidBridgeCommandError(ack.get("error") or f"Command '{action}' failed")
