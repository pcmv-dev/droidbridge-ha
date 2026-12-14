"""Switch entities for DroidBridge."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from homeassistant.components.switch import SwitchEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .coordinator import DroidBridgeCoordinator
from .entity import DroidBridgeEntity


@dataclass(frozen=True)
class _SwitchSpec:
    key: str
    name: str
    icon: str
    state_key: str
    on_action: str
    on_params: dict[str, Any]
    off_action: str
    off_params: dict[str, Any]


_SWITCH_SPECS: tuple[_SwitchSpec, ...] = (
    _SwitchSpec(
        key="screen",
        name="Screen",
        icon="mdi:cellphone",
        state_key="screen_on",
        on_action="screen_wake",
        on_params={"launch_pinned": True},
        off_action="screen_sleep",
        off_params={},
    ),
    _SwitchSpec(
        key="blackout",
        name="Blackout",
        icon="mdi:eye-off-outline",
        state_key="blackout",
        on_action="set_blackout",
        on_params={"enabled": True},
        off_action="set_blackout",
        off_params={"enabled": False},
    ),
    _SwitchSpec(
        key="keep_awake",
        name="Keep Awake",
        icon="mdi:coffee-outline",
        state_key="keep_awake",
        on_action="set_keep_awake",
        on_params={"enabled": True},
        off_action="set_keep_awake",
        off_params={"enabled": False},
    ),
    _SwitchSpec(
        key="auto_brightness",
        name="Auto Brightness",
        icon="mdi:brightness-auto",
        state_key="auto_brightness",
        on_action="set_auto_brightness",
        on_params={"enabled": True},
        off_action="set_auto_brightness",
        off_params={"enabled": False},
    ),
    _SwitchSpec(
        key="dnd",
        name="Do Not Disturb",
        icon="mdi:minus-circle-outline",
        state_key="dnd",
        on_action="set_dnd",
        on_params={"enabled": True},
        off_action="set_dnd",
        off_params={"enabled": False},
    ),
)


class DroidBridgeSwitch(DroidBridgeEntity, SwitchEntity):
    """Switch entity backed by a DroidBridge command."""

    def __init__(self, coordinator: DroidBridgeCoordinator, spec: _SwitchSpec) -> None:
        super().__init__(coordinator, spec.key, spec.name)
        self._spec = spec
        self._attr_icon = spec.icon

    @property
    def is_on(self) -> bool | None:
        val = self.coordinator.state.get(self._spec.state_key)
        return None if val is None else bool(val)

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self._async_send(self._spec.on_action, dict(self._spec.on_params))

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self._async_send(self._spec.off_action, dict(self._spec.off_params))


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up DroidBridge switches from a config entry."""
    coordinator: DroidBridgeCoordinator = hass.data[DOMAIN]["entries"][entry.entry_id]
    async_add_entities(
        [
            DroidBridgeSwitch(coordinator, spec)
            for spec in _SWITCH_SPECS
            if coordinator.is_control_exposed(spec.key)
        ]
    )
