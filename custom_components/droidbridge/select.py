"""Select entities for DroidBridge."""

from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN, TRANSPORT_MODES
from .coordinator import DroidBridgeCoordinator
from .entity import DroidBridgeEntity


class DroidBridgeTransportModeSelect(DroidBridgeEntity, SelectEntity):
    """Select between LAN-only and Remote Auto transport modes."""

    _attr_icon = "mdi:lan-connect"
    _attr_entity_category = EntityCategory.CONFIG
    _attr_options = TRANSPORT_MODES

    def __init__(self, coordinator: DroidBridgeCoordinator) -> None:
        super().__init__(coordinator, "transport_mode", "Transport Mode")

    @property
    def current_option(self) -> str | None:
        mode = self.coordinator.state.get("transport_mode")
        if mode in TRANSPORT_MODES:
            return str(mode)
        return None

    async def async_select_option(self, option: str) -> None:
        await self._async_send("set_transport_mode", {"mode": option})


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up DroidBridge select entities from a config entry."""
    coordinator: DroidBridgeCoordinator = hass.data[DOMAIN]["entries"][entry.entry_id]
    if coordinator.is_control_exposed("transport_mode"):
        async_add_entities([DroidBridgeTransportModeSelect(coordinator)])
