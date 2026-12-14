"""Button entities for DroidBridge."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from homeassistant.components.button import ButtonEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .coordinator import DroidBridgeCoordinator
from .entity import DroidBridgeEntity


@dataclass(frozen=True)
class _ButtonSpec:
    key: str
    name: str
    icon: str
    action: str
    params: dict[str, Any]


_BUTTON_SPECS: tuple[_ButtonSpec, ...] = (
    _ButtonSpec(
        key="wake_launch_panel",
        name="Wake & Launch Panel",
        icon="mdi:cellphone-arrow-down",
        action="screen_wake",
        params={"launch_pinned": True},
    ),
    _ButtonSpec(
        key="sleep_screen",
        name="Sleep Screen",
        icon="mdi:cellphone-off",
        action="screen_sleep",
        params={},
    ),
    _ButtonSpec(
        key="relaunch_pinned_app",
        name="Relaunch Pinned App",
        icon="mdi:application-export",
        action="launch_app",
        params={},
    ),
    _ButtonSpec(
        key="refresh_status",
        name="Refresh Status",
        icon="mdi:refresh",
        action="refresh",
        params={},
    ),
)


class DroidBridgeButton(DroidBridgeEntity, ButtonEntity):
    """Button entity triggering a DroidBridge device action."""

    def __init__(self, coordinator: DroidBridgeCoordinator, spec: _ButtonSpec) -> None:
        super().__init__(coordinator, spec.key, spec.name)
        self._spec = spec
        self._attr_icon = spec.icon

    async def async_press(self) -> None:
        await self._async_send(self._spec.action, dict(self._spec.params))


_BUTTON_CONTROL_KEYS: dict[str, str] = {
    "wake_launch_panel": "screen",
    "sleep_screen": "screen",
    "relaunch_pinned_app": "app_launch",
}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up DroidBridge buttons from a config entry."""
    coordinator: DroidBridgeCoordinator = hass.data[DOMAIN]["entries"][entry.entry_id]
    async_add_entities(
        [
            DroidBridgeButton(coordinator, spec)
            for spec in _BUTTON_SPECS
            if (ctrl := _BUTTON_CONTROL_KEYS.get(spec.key)) is None
            or coordinator.is_control_exposed(ctrl)
        ]
    )
