"""Number entities for DroidBridge."""

from __future__ import annotations

from dataclasses import dataclass

from homeassistant.components.number import NumberEntity, NumberMode
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import PERCENTAGE, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import DOMAIN
from .coordinator import DroidBridgeCoordinator
from .entity import DroidBridgeEntity


@dataclass(frozen=True)
class _NumberSpec:
    key: str
    name: str
    icon: str
    state_key: str
    action: str
    param_key: str
    min_value: float
    max_value: float
    step: float
    unit: str
    mode: NumberMode


_NUMBER_SPECS: tuple[_NumberSpec, ...] = (
    _NumberSpec(
        key="brightness",
        name="Brightness",
        icon="mdi:brightness-6",
        state_key="brightness",
        action="set_brightness",
        param_key="value",
        min_value=0.0,
        max_value=100.0,
        step=1.0,
        unit=PERCENTAGE,
        mode=NumberMode.SLIDER,
    ),
    _NumberSpec(
        key="media_volume",
        name="Media Volume",
        icon="mdi:volume-high",
        state_key="media_volume",
        action="set_media_volume",
        param_key="value",
        min_value=0.0,
        max_value=100.0,
        step=1.0,
        unit=PERCENTAGE,
        mode=NumberMode.SLIDER,
    ),
    _NumberSpec(
        key="screen_timeout",
        name="Screen Timeout",
        icon="mdi:timer-sand",
        state_key="screen_timeout_s",
        action="set_screen_timeout",
        param_key="seconds",
        min_value=15.0,
        max_value=1800.0,
        step=15.0,
        unit=UnitOfTime.SECONDS,
        mode=NumberMode.BOX,
    ),
)


class DroidBridgeNumber(DroidBridgeEntity, NumberEntity):
    """Numeric control entity for DroidBridge."""

    def __init__(self, coordinator: DroidBridgeCoordinator, spec: _NumberSpec) -> None:
        super().__init__(coordinator, spec.key, spec.name)
        self._spec = spec
        self._attr_icon = spec.icon
        self._attr_native_min_value = spec.min_value
        self._attr_native_max_value = spec.max_value
        self._attr_native_step = spec.step
        self._attr_native_unit_of_measurement = spec.unit
        self._attr_mode = spec.mode

    @property
    def native_value(self) -> float | None:
        val = self.coordinator.state.get(self._spec.state_key)
        return None if val is None else float(val)

    async def async_set_native_value(self, value: float) -> None:
        await self._async_send(self._spec.action, {self._spec.param_key: int(round(value))})


async def async_setup_entry(
    hass: HomeAssistant,
    entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
) -> None:
    """Set up DroidBridge number entities from a config entry."""
    coordinator: DroidBridgeCoordinator = hass.data[DOMAIN]["entries"][entry.entry_id]
    async_add_entities(
        [
            DroidBridgeNumber(coordinator, spec)
            for spec in _NUMBER_SPECS
            if coordinator.is_control_exposed(spec.key)
        ]
    )
