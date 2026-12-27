"""DroidBridge Home Assistant integration."""

from __future__ import annotations

from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, ServiceCall
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.device_registry import DeviceInfo

from .config_flow import normalize_device_id
from .const import DOMAIN, PLATFORMS, VERSION
from .coordinator import DroidBridgeCoordinator
from .websocket_view import DroidBridgeWebSocketView


def build_device_info(coordinator: DroidBridgeCoordinator) -> DeviceInfo:
    """Return consistent DeviceInfo for a paired DroidBridge device."""
    return DeviceInfo(
        identifiers={(DOMAIN, f"{DOMAIN}_{coordinator.device_id}")},
        name=coordinator.device_name,
        manufacturer=coordinator.device_meta.get("manufacturer") or "DroidBridge",
        model=coordinator.device_meta.get("model") or "Android Panel",
        sw_version=coordinator.device_meta.get("app_version") or VERSION,
    )


def _get_domain_store(hass: HomeAssistant) -> dict[str, Any]:
    return hass.data.setdefault(
        DOMAIN,
        {
            "entries": {},
            "by_device_id": {},
            "view_registered": False,
            "services_registered": False,
        },
    )


def _resolve_coordinator(
    hass: HomeAssistant,
    *,
    entry_id: str | None = None,
    device_id: str | None = None,
) -> DroidBridgeCoordinator | None:
    store = _get_domain_store(hass)
    if entry_id:
        return store["entries"].get(entry_id)
    if device_id:
        norm = normalize_device_id(device_id)
        return store["by_device_id"].get(norm)
    return next(iter(store["entries"].values()), None)


async def _async_dispatch_service_command(
    hass: HomeAssistant,
    call: ServiceCall,
    action: str,
    params: dict[str, Any],
) -> None:
    coord = _resolve_coordinator(
        hass,
        entry_id=call.data.get("entry_id"),
        device_id=call.data.get("device_id"),
    )
    if coord is None:
        raise HomeAssistantError("No matching DroidBridge device is configured")
    ack = await coord.async_send_command(action, params)
    if not ack.get("ok"):
        raise HomeAssistantError(ack.get("error") or f"DroidBridge command '{action}' failed")


async def _async_register_services(hass: HomeAssistant) -> None:
    store = _get_domain_store(hass)
    if store["services_registered"]:
        return

    async def handle_launch_app(call: ServiceCall) -> None:
        params: dict[str, Any] = {}
        for key in ("package_name", "url"):
            if key in call.data and call.data[key]:
                params[key] = str(call.data[key])
        await _async_dispatch_service_command(hass, call, "launch_app", params)

    async def handle_speak_tts(call: ServiceCall) -> None:
        message = str(call.data.get("message") or "").strip()
        if not message:
            raise HomeAssistantError("DroidBridge speak_tts requires a non-empty 'message'")
        params: dict[str, Any] = {"message": message}
        if "volume" in call.data and call.data["volume"] is not None:
            params["volume"] = int(call.data["volume"])
        await _async_dispatch_service_command(hass, call, "speak_tts", params)

    async def handle_play_chime(call: ServiceCall) -> None:
        params: dict[str, Any] = {}
        if "tone" in call.data and call.data["tone"]:
            params["tone"] = str(call.data["tone"])
        if "volume" in call.data and call.data["volume"] is not None:
            params["volume"] = int(call.data["volume"])
        await _async_dispatch_service_command(hass, call, "play_chime", params)

    async def handle_set_blackout(call: ServiceCall) -> None:
        params = {"enabled": bool(call.data.get("enabled", True))}
        await _async_dispatch_service_command(hass, call, "set_blackout", params)

    async def handle_trigger_routine(call: ServiceCall) -> None:
        tag = str(call.data.get("tag") or "").strip()
        if not tag:
            raise HomeAssistantError("DroidBridge trigger_routine requires a non-empty 'tag'")
        params: dict[str, Any] = {"tag": tag}
        for key in ("title", "body"):
            if key in call.data and call.data[key]:
                params[key] = str(call.data[key])
        await _async_dispatch_service_command(hass, call, "trigger_routine", params)

    hass.services.async_register(DOMAIN, "launch_app", handle_launch_app)
    hass.services.async_register(DOMAIN, "speak_tts", handle_speak_tts)
    hass.services.async_register(DOMAIN, "play_chime", handle_play_chime)
    hass.services.async_register(DOMAIN, "set_blackout", handle_set_blackout)
    hass.services.async_register(DOMAIN, "trigger_routine", handle_trigger_routine)
    store["services_registered"] = True


async def _async_reload_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    await hass.config_entries.async_reload(entry.entry_id)


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up a DroidBridge device from a config entry."""
    store = _get_domain_store(hass)
    if not store["view_registered"]:
        hass.http.register_view(DroidBridgeWebSocketView(hass))
        store["view_registered"] = True

    await _async_register_services(hass)

    coordinator = DroidBridgeCoordinator(hass, entry)
    store["entries"][entry.entry_id] = coordinator
    store["by_device_id"][normalize_device_id(coordinator.device_id)] = coordinator

    entry.async_on_unload(entry.add_update_listener(_async_reload_entry))
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a DroidBridge config entry."""
    store = _get_domain_store(hass)
    coordinator: DroidBridgeCoordinator | None = store["entries"].get(entry.entry_id)
    if coordinator is not None:
        await coordinator.async_stop()

    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        store["entries"].pop(entry.entry_id, None)
        if coordinator is not None:
            norm_id = normalize_device_id(coordinator.device_id)
            if store["by_device_id"].get(norm_id) is coordinator:
                store["by_device_id"].pop(norm_id, None)
    return unload_ok
