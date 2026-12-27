"""Coordinator managing WebSocket connection, telemetry state, and commands for DroidBridge."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
import hmac
import json
import logging
import secrets
from typing import Any, Callable

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.util import dt as dt_util

from .const import (
    CONF_DEVICE_ID,
    CONF_DEVICE_NAME,
    CONF_EXPOSED_CONTROLS,
    CONF_TOKEN,
    CONTROL_ENTITY_KEYS,
    DEFAULT_CMD_TIMEOUT_S,
    DOMAIN,
    HEARTBEAT_INTERVAL_S,
    PROTOCOL_VERSION,
)

_LOGGER = logging.getLogger(__name__)

_OPTIMISTIC_KEYS: dict[str, tuple[str, str]] = {
    "set_blackout": ("enabled", "blackout"),
    "set_keep_awake": ("enabled", "keep_awake"),
    "set_brightness": ("value", "brightness"),
    "set_auto_brightness": ("enabled", "auto_brightness"),
    "set_media_volume": ("value", "media_volume"),
    "set_screen_timeout": ("seconds", "screen_timeout_s"),
    "set_dnd": ("enabled", "dnd"),
    "set_transport_mode": ("mode", "transport_mode"),
}


class DroidBridgeCommandError(HomeAssistantError):
    """Raised when a command cannot be sent or fails on the device."""


class DroidBridgeCoordinator:
    """Tracks one paired DroidBridge Android device over WebSocket."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        self.hass = hass
        self.entry = entry
        self.device_id: str = str(entry.data[CONF_DEVICE_ID])
        self.device_name: str = str(entry.data.get(CONF_DEVICE_NAME) or self.device_id)
        self.token: str = str(entry.data[CONF_TOKEN])

        self.online: bool = False
        self.active_transport: str = "offline"
        self.state: dict[str, Any] = {}
        self.capabilities: dict[str, bool] = {}
        self.device_meta: dict[str, str] = {}
        self.last_seen: datetime | None = None
        raw_exposed = entry.data.get(CONF_EXPOSED_CONTROLS)
        self.exposed_controls: set[str] | None = (
            {str(x) for x in raw_exposed} if isinstance(raw_exposed, list) else None
        )

        self._ws: Any = None
        self._pending_cmds: dict[str, asyncio.Future[dict[str, Any]]] = {}
        self._listeners: set[Callable[[], None]] = set()
        self._reload_pending: bool = False

    def is_control_exposed(self, control_key: str) -> bool:
        """Return True if the given control capability is exposed by the device."""
        return self.exposed_controls is None or control_key in self.exposed_controls

    def verify_token(self, candidate: str | None) -> bool:
        """Validate a bearer token using constant-time comparison."""
        if not candidate or not self.token:
            return False
        return hmac.compare_digest(candidate.encode("utf-8"), self.token.encode("utf-8"))

    def async_add_listener(self, callback_fn: Callable[[], None]) -> Callable[[], None]:
        """Register an entity listener for coordinator updates."""
        self._listeners.add(callback_fn)

        def _remove() -> None:
            self._listeners.discard(callback_fn)

        return _remove

    def _notify_listeners(self) -> None:
        for listener in list(self._listeners):
            try:
                listener()
            except Exception:  # pragma: no cover - defensive guard
                _LOGGER.exception("Error notifying DroidBridge listener for %s", self.device_id)

    async def async_attach_websocket(self, ws: Any) -> None:
        """Attach a new WebSocket connection, cleanly superseding any previous socket."""
        old_ws = self._ws
        self._ws = ws
        if old_ws is not None and old_ws is not ws:
            try:
                await old_ws.close(code=1000, message=b"Replaced by new connection")
            except Exception:
                pass

    async def async_detach_websocket(self, ws: Any) -> None:
        """Mark the device offline only if the closing socket is still the active one."""
        if self._ws is not ws:
            return
        self._ws = None
        self.online = False
        self.active_transport = "offline"
        self._fail_pending_commands("Device disconnected")
        self._notify_listeners()

    def _fail_pending_commands(self, reason: str) -> None:
        for cmd_id, fut in list(self._pending_cmds.items()):
            if not fut.done():
                fut.set_exception(DroidBridgeCommandError(reason))
            self._pending_cmds.pop(cmd_id, None)

    async def async_handle_websocket(self, ws: Any) -> None:
        """Run the receive loop for an authenticated WebSocket client."""
        await self.async_attach_websocket(ws)
        try:
            async for msg in ws:
                msg_type = getattr(msg, "type", None)
                if msg_type is not None and str(msg_type) not in ("WSMsgType.TEXT", "1", "text"):
                    if str(msg_type) in ("WSMsgType.ERROR", "WSMsgType.CLOSE", "WSMsgType.CLOSED", "8", "257", "258"):
                        break
                    continue
                raw = getattr(msg, "data", msg)
                if not isinstance(raw, str):
                    continue
                await self.async_process_raw_message(ws, raw)
        except asyncio.CancelledError:
            raise
        except Exception:
            _LOGGER.exception("WebSocket loop error for DroidBridge %s", self.device_id)
        finally:
            await self.async_detach_websocket(ws)

    async def async_process_raw_message(self, ws: Any, raw: str) -> None:
        """Parse and dispatch a single JSON WebSocket frame."""
        if self._ws is not ws:
            return
        try:
            payload = json.loads(raw)
        except json.JSONDecodeError:
            _LOGGER.warning("Ignoring invalid JSON from %s", self.device_id)
            return

        if not isinstance(payload, dict):
            return

        msg_type = payload.get("type")
        if msg_type == "hello":
            await self._handle_hello(ws, payload)
        elif msg_type == "state":
            self._handle_state(payload)
        elif msg_type == "cmd_ack":
            self._handle_cmd_ack(payload)
        elif msg_type == "cleanup_entities":
            raw_exposed = payload.get("exposed_controls")
            if isinstance(raw_exposed, list):
                self._apply_exposed_controls(raw_exposed, force_cleanup=True)
            elif self.exposed_controls is not None:
                self._apply_exposed_controls(sorted(self.exposed_controls), force_cleanup=True)
        elif msg_type == "ping":
            await self._send_json(
                ws,
                {
                    "type": "pong",
                    "ts": payload.get("ts") or self._now_iso(),
                },
            )

    async def _handle_hello(self, ws: Any, payload: dict[str, Any]) -> None:
        if self._ws is not ws:
            self._ws = ws
        self.online = True
        self.active_transport = str(payload.get("transport") or "lan")
        self.last_seen = self._now_dt()
        self.capabilities = {
            str(k): bool(v)
            for k, v in dict(payload.get("capabilities") or {}).items()
        }
        for key in ("model", "manufacturer", "android_version", "app_version"):
            val = payload.get(key)
            if val is not None:
                self.device_meta[key] = str(val)

        await self._send_json(
            ws,
            {
                "type": "hello_ack",
                "protocol": PROTOCOL_VERSION,
                "server_time": self._now_iso(),
                "heartbeat_interval_s": HEARTBEAT_INTERVAL_S,
            },
        )
        if "exposed_controls" in payload:
            self._apply_exposed_controls(payload.get("exposed_controls"))
        self._notify_listeners()

    def _handle_state(self, payload: dict[str, Any]) -> None:
        if self._ws is not None:
            self.online = True
        self.last_seen = self._now_dt()
        if "transport" in payload and payload["transport"]:
            self.active_transport = str(payload["transport"])

        updated = dict(self.state)
        for key, value in payload.items():
            if key != "type":
                updated[key] = value
        self.state = updated
        if "exposed_controls" in payload:
            self._apply_exposed_controls(payload.get("exposed_controls"))
        self._notify_listeners()

    def _apply_exposed_controls(self, raw: Any, *, force_cleanup: bool = False) -> None:
        if not isinstance(raw, list):
            return
        new_set = {str(x) for x in raw}
        changed = self.exposed_controls != new_set
        if not changed and not force_cleanup:
            return
        self.exposed_controls = new_set
        if not self._reload_pending:
            self._reload_pending = True
            try:
                self.hass.async_create_task(
                    self.async_prune_and_reload(update_entry=changed, force_reload=force_cleanup)
                )
            except Exception:
                self._reload_pending = False

    async def async_prune_and_reload(
        self, *, update_entry: bool = True, force_reload: bool = False
    ) -> None:
        """Remove disabled control entities from HA's entity registry and reload the entry."""
        try:
            if self.exposed_controls is not None:
                from homeassistant.helpers import entity_registry as er

                registry = er.async_get(self.hass)
                prefix = f"{DOMAIN}_{self.device_id}_"
                all_controlled = {
                    suffix
                    for suffixes in CONTROL_ENTITY_KEYS.values()
                    for suffix in suffixes
                }
                allowed = {
                    suffix
                    for ctrl in self.exposed_controls
                    for suffix in CONTROL_ENTITY_KEYS.get(ctrl, ())
                }
                for ent in list(er.async_entries_for_config_entry(registry, self.entry.entry_id)):
                    uid = ent.unique_id or ""
                    if not uid.startswith(prefix):
                        continue
                    suffix = uid[len(prefix) :]
                    if suffix in all_controlled and suffix not in allowed:
                        registry.async_remove(ent.entity_id)

            reloaded_by_update = False
            if update_entry and self.exposed_controls is not None:
                updated_data = {**self.entry.data, CONF_EXPOSED_CONTROLS: sorted(self.exposed_controls)}
                if updated_data != self.entry.data:
                    self.hass.config_entries.async_update_entry(self.entry, data=updated_data)
                    reloaded_by_update = True

            if force_reload and not reloaded_by_update:
                await self.hass.config_entries.async_reload(self.entry.entry_id)
        except Exception:
            _LOGGER.debug("Skipping entity prune/reload for %s", self.device_id, exc_info=True)
        finally:
            self._reload_pending = False

    def _handle_cmd_ack(self, payload: dict[str, Any]) -> None:
        self.last_seen = self._now_dt()
        cmd_id = payload.get("id")
        action = payload.get("action")
        ok = bool(payload.get("ok"))
        err = payload.get("error")
        if action:
            summary = f"{action}: ok" if ok else f"{action}: {err or 'error'}"
            self.state = {**self.state, "last_command": summary}
            self._notify_listeners()

        if isinstance(cmd_id, str) and cmd_id in self._pending_cmds:
            fut = self._pending_cmds[cmd_id]
            if not fut.done():
                fut.set_result(payload)

    async def async_send_command(
        self,
        action: str,
        params: dict[str, Any] | None = None,
        timeout: float = DEFAULT_CMD_TIMEOUT_S,
    ) -> dict[str, Any]:
        """Send a command to the device and await its acknowledgment."""
        ws = self._ws
        if not self.online or ws is None:
            raise DroidBridgeCommandError(f"DroidBridge device {self.device_id} is offline")

        cmd_id = f"cmd_{secrets.token_hex(6)}"
        loop = asyncio.get_running_loop()
        fut: asyncio.Future[dict[str, Any]] = loop.create_future()
        self._pending_cmds[cmd_id] = fut

        message = {
            "type": "cmd",
            "id": cmd_id,
            "action": action,
            "params": params or {},
        }
        try:
            try:
                await self._send_json(ws, message)
            except Exception as err:
                raise DroidBridgeCommandError(
                    f"Failed to send '{action}' to {self.device_id}: {err}"
                ) from err
            ack = await asyncio.wait_for(fut, timeout=timeout)
        finally:
            self._pending_cmds.pop(cmd_id, None)

        if ack.get("ok"):
            self._apply_optimistic_state(action, params or {})
        return ack

    def _apply_optimistic_state(self, action: str, params: dict[str, Any]) -> None:
        updated = dict(self.state)
        if action in _OPTIMISTIC_KEYS:
            param_key, state_key = _OPTIMISTIC_KEYS[action]
            if param_key in params:
                updated[state_key] = params[param_key]
        elif action == "screen_wake":
            updated["screen_on"] = True
        elif action == "screen_sleep":
            updated["screen_on"] = False
        else:
            return
        self.state = updated
        self._notify_listeners()

    async def _send_json(self, ws: Any, payload: dict[str, Any]) -> None:
        raw = json.dumps(payload, separators=(",", ":"))
        await ws.send_str(raw)

    async def async_stop(self) -> None:
        """Close active socket and cancel pending commands during unload."""
        ws = self._ws
        self._ws = None
        self.online = False
        self.active_transport = "offline"
        self._fail_pending_commands("Integration unloading")
        if ws is not None:
            try:
                await ws.close(code=1001, message=b"Integration unloaded")
            except Exception:
                pass
        self._notify_listeners()

    @staticmethod
    def _now_dt() -> datetime:
        try:
            return dt_util.utcnow()
        except Exception:  # pragma: no cover - fallback for stubbed tests
            return datetime.now(timezone.utc)

    @classmethod
    def _now_iso(cls) -> str:
        return cls._now_dt().isoformat()
