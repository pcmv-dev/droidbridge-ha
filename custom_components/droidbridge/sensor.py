"""Sensor entities for DroidBridge."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import (
    EntityCategory,
    PERCENTAGE,
    SIGNAL_STRENGTH_DECIBELS_MILLIWATT,
    UnitOfElectricPotential,
    UnitOfTemperature,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .coordinator import DroidBridgeCoordinator
from .entity import DroidBridgeEntity


@dataclass(frozen=True)
class _SensorSpec:
    key: str
    name: str
    icon: str
    value_fn: Callable[[DroidBridgeCoordinator], Any]
    device_class: SensorDeviceClass | None = None
    state_class: SensorStateClass | None = None
    unit: str | None = None
    entity_category: EntityCategory | None = None
    always_available: bool = False


_SENSOR_SPECS: tuple[_SensorSpec, ...] = (
    _SensorSpec(
        key="battery_level",
        name="Battery Level",
        icon="mdi:battery",
        value_fn=lambda c: c.state.get("battery_level"),
        device_class=SensorDeviceClass.BATTERY,
        state_class=SensorStateClass.MEASUREMENT,
        unit=PERCENTAGE,
    ),
    _SensorSpec(
        key="battery_temp",
        name="Battery Temperature",
        icon="mdi:thermometer",
        value_fn=lambda c: c.state.get("battery_temp_c"),
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        unit=UnitOfTemperature.CELSIUS,
    ),
    _SensorSpec(
        key="battery_voltage",
        name="Battery Voltage",
        icon="mdi:flash-triangle-outline",
        value_fn=lambda c: c.state.get("battery_voltage_v"),
        device_class=SensorDeviceClass.VOLTAGE,
        state_class=SensorStateClass.MEASUREMENT,
        unit=UnitOfElectricPotential.VOLT,
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    _SensorSpec(
        key="charging_state",
        name="Charging State",
        icon="mdi:battery-charging",
        value_fn=lambda c: c.state.get("charging_state"),
    ),
    _SensorSpec(
        key="wifi_ssid",
        name="Wi-Fi SSID",
        icon="mdi:wifi",
        value_fn=lambda c: c.state.get("wifi_ssid"),
    ),
    _SensorSpec(
        key="wifi_rssi",
        name="Wi-Fi Signal",
        icon="mdi:wifi-strength-3",
        value_fn=lambda c: c.state.get("wifi_rssi_dbm"),
        device_class=SensorDeviceClass.SIGNAL_STRENGTH,
        state_class=SensorStateClass.MEASUREMENT,
        unit=SIGNAL_STRENGTH_DECIBELS_MILLIWATT,
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    _SensorSpec(
        key="ip_address",
        name="IP Address",
        icon="mdi:ip-network-outline",
        value_fn=lambda c: c.state.get("ip_address"),
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    _SensorSpec(
        key="active_transport",
        name="Active Transport",
        icon="mdi:swap-horizontal-bold",
        value_fn=lambda c: c.active_transport,
        always_available=True,
    ),
    _SensorSpec(
        key="foreground_app",
        name="Foreground App",
        icon="mdi:application-outline",
        value_fn=lambda c: c.state.get("foreground_app"),
    ),
    _SensorSpec(
        key="uptime",
        name="Uptime",
        icon="mdi:timer-outline",
        value_fn=lambda c: _format_uptime(c.state.get("uptime_s")),
        entity_category=EntityCategory.DIAGNOSTIC,
    ),
    _SensorSpec(
        key="last_command",
        name="Last Command",
        icon="mdi:console-line",
        value_fn=lambda c: c.state.get("last_command"),
        entity_category=EntityCategory.DIAGNOSTIC,
        always_available=True,
    ),
)


def _format_uptime(raw_seconds: Any) -> str | None:
    """Format uptime seconds into a concise human-readable duration."""
    if raw_seconds is None:
        return None
    try:
        total = max(0, int(raw_seconds))
    except (TypeError, ValueError):
        return None
    days, rem = divmod(total, 86400)
    hours, rem = divmod(rem, 3600)
    minutes, seconds = divmod(rem, 60)
    if days > 0:
        return f"{days}d {hours}h {minutes}m"
    if hours > 0:
        return f"{hours}h {minutes}m"
    if minutes > 0:
        return f"{minutes}m"
    return f"{seconds}s"


class DroidBridgeSensor(DroidBridgeEntity, SensorEntity):
    """Telemetry sensor entity for DroidBridge."""

    def __init__(self, coordinator: DroidBridgeCoordinator, spec: _SensorSpec) -> None:
        super().__init__(
            coordinator,
            spec.key,
            spec.name,
            always_available=spec.always_available,
        )
        self._spec = spec
        self._attr_icon = spec.icon
        self._attr_device_class = spec.device_class
        self._attr_state_class = spec.state_class
        self._attr_native_unit_of_measurement = spec.unit
        self._attr_entity_category = spec.entity_category

    @property
    def native_value(self) -> Any:
        return self._spec.value_fn(self.coordinator)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up DroidBridge sensors from a config entry."""
    coordinator: DroidBridgeCoordinator = hass.data[DOMAIN]["entries"][entry.entry_id]
    async_add_entities([DroidBridgeSensor(coordinator, spec) for spec in _SENSOR_SPECS])
