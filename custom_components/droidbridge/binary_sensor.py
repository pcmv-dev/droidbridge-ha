"""Binary sensor entities for DroidBridge."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Callable

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .coordinator import DroidBridgeCoordinator
from .entity import DroidBridgeEntity


def _lock_sensor_state(coord: DroidBridgeCoordinator) -> bool | None:
    """Map device_locked to HA LOCK semantics (False = Locked, True = Unlocked)."""
    val = coord.state.get("device_locked")
    return None if val is None else (not bool(val))


@dataclass(frozen=True)
class _BinarySensorSpec:
    key: str
    name: str
    icon: str
    value_fn: Callable[[DroidBridgeCoordinator], bool | None]
    device_class: BinarySensorDeviceClass | None = None
    entity_category: EntityCategory | None = None
    always_available: bool = False


_BINARY_SENSOR_SPECS: tuple[_BinarySensorSpec, ...] = (
    _BinarySensorSpec(
        key="connected",
        name="Connected",
        icon="mdi:lan-check",
        value_fn=lambda c: c.online,
        device_class=BinarySensorDeviceClass.CONNECTIVITY,
        always_available=True,
    ),
    _BinarySensorSpec(
        key="charging",
        name="Charging",
        icon="mdi:battery-charging",
        value_fn=lambda c: c.state.get("charging"),
        device_class=BinarySensorDeviceClass.BATTERY_CHARGING,
    ),
    _BinarySensorSpec(
        key="screen_on",
        name="Screen On",
        icon="mdi:cellphone-check",
        value_fn=lambda c: c.state.get("screen_on"),
    ),
    _BinarySensorSpec(
        key="device_locked",
        name="Device Locked",
        icon="mdi:lock-outline",
        value_fn=_lock_sensor_state,
        device_class=BinarySensorDeviceClass.LOCK,
    ),
    _BinarySensorSpec(
        key="permission_problem",
        name="Permission Problem",
        icon="mdi:shield-alert-outline",
        value_fn=lambda c: c.state.get("permission_problem"),
        device_class=BinarySensorDeviceClass.PROBLEM,
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
)


class DroidBridgeBinarySensor(DroidBridgeEntity, BinarySensorEntity):
    """Binary sensor entity for DroidBridge."""

    def __init__(self, coordinator: DroidBridgeCoordinator, spec: _BinarySensorSpec) -> None:
        super().__init__(
            coordinator,
            spec.key,
            spec.name,
            always_available=spec.always_available,
        )
        self._spec = spec
        self._attr_icon = spec.icon
        self._attr_device_class = spec.device_class
        self._attr_entity_category = spec.entity_category

    @property
    def is_on(self) -> bool | None:
        val = self._spec.value_fn(self.coordinator)
        return None if val is None else bool(val)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up DroidBridge binary sensors from a config entry."""
    coordinator: DroidBridgeCoordinator = hass.data[DOMAIN]["entries"][entry.entry_id]
    async_add_entities([DroidBridgeBinarySensor(coordinator, spec) for spec in _BINARY_SENSOR_SPECS])
