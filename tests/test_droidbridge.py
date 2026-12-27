"""Standalone unit tests for the DroidBridge Home Assistant custom integration."""

from __future__ import annotations

import asyncio
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
import types
import unittest


def _install_stubs() -> None:
    if "aiohttp" not in sys.modules:
        aiohttp = types.ModuleType("aiohttp")

        class _FakeResponse:
            def __init__(self, status: int = 200, text: str = "") -> None:
                self.status = status
                self.text = text

        class _FakeWebSocketResponse:
            def __init__(self, heartbeat: float = 30.0) -> None:
                self.heartbeat = heartbeat
                self.prepared = False

            async def prepare(self, request):
                self.prepared = True
                return self

            def __aiter__(self):
                return self

            async def __anext__(self):
                raise StopAsyncIteration

        aiohttp.web = types.SimpleNamespace(
            Request=object,
            StreamResponse=object,
            Response=_FakeResponse,
            WebSocketResponse=_FakeWebSocketResponse,
        )
        sys.modules["aiohttp"] = aiohttp

    if "voluptuous" not in sys.modules:
        vol = types.ModuleType("voluptuous")
        vol.Schema = lambda s: s
        vol.Required = lambda k, default=None: k
        vol.Optional = lambda k, default=None: k
        sys.modules["voluptuous"] = vol

    ha = types.ModuleType("homeassistant")

    ha_const = types.ModuleType("homeassistant.const")
    ha_const.Platform = types.SimpleNamespace(
        SWITCH="switch",
        NUMBER="number",
        SELECT="select",
        BUTTON="button",
        SENSOR="sensor",
        BINARY_SENSOR="binary_sensor",
    )
    ha_const.EntityCategory = types.SimpleNamespace(CONFIG="config", DIAGNOSTIC="diagnostic")
    ha_const.PERCENTAGE = "%"
    ha_const.SIGNAL_STRENGTH_DECIBELS_MILLIWATT = "dBm"
    ha_const.UnitOfElectricPotential = types.SimpleNamespace(VOLT="V")
    ha_const.UnitOfTemperature = types.SimpleNamespace(CELSIUS="°C")
    ha_const.UnitOfTime = types.SimpleNamespace(SECONDS="s")

    ha_core = types.ModuleType("homeassistant.core")
    ha_core.HomeAssistant = object
    ha_core.ServiceCall = object
    ha_core.callback = lambda fn: fn

    ha_exc = types.ModuleType("homeassistant.exceptions")

    class _HomeAssistantError(Exception):
        pass

    ha_exc.HomeAssistantError = _HomeAssistantError

    ha_cfg = types.ModuleType("homeassistant.config_entries")

    class _ConfigFlow:
        def __init_subclass__(cls, domain: str | None = None, **kwargs) -> None:
            cls.domain = domain

    class _OptionsFlow:
        pass

    ha_cfg.ConfigEntry = object
    ha_cfg.ConfigFlow = _ConfigFlow
    ha_cfg.ConfigFlowResult = dict
    ha_cfg.OptionsFlow = _OptionsFlow

    ha_helpers = types.ModuleType("homeassistant.helpers")
    ha_dev_reg = types.ModuleType("homeassistant.helpers.device_registry")
    ha_dev_reg.DeviceInfo = dict
    ha_network = types.ModuleType("homeassistant.helpers.network")
    ha_network.get_url = lambda hass, allow_external=True, prefer_external=False: (
        "https://ha.example.com" if prefer_external else "http://10.1.1.25:8123"
    )
    sys.modules["homeassistant.helpers.network"] = ha_network

    ha_entity = types.ModuleType("homeassistant.helpers.entity")

    class _BaseEntity:
        _attr_has_entity_name = False
        _attr_should_poll = False
        _attr_name = None
        _attr_unique_id = None
        _attr_device_info = None
        _attr_icon = None
        _attr_entity_category = None

        def async_on_remove(self, func) -> None:
            self._unsub = func

        def async_write_ha_state(self) -> None:
            pass

    ha_entity.Entity = _BaseEntity

    ha_ep = types.ModuleType("homeassistant.helpers.entity_platform")
    ha_ep.AddEntitiesCallback = object

    ha_components = types.ModuleType("homeassistant.components")
    ha_http = types.ModuleType("homeassistant.components.http")

    class _HomeAssistantView:
        pass

    ha_http.HomeAssistantView = _HomeAssistantView

    ha_switch = types.ModuleType("homeassistant.components.switch")
    ha_switch.SwitchEntity = type("SwitchEntity", (_BaseEntity,), {})

    ha_number = types.ModuleType("homeassistant.components.number")
    ha_number.NumberEntity = type("NumberEntity", (_BaseEntity,), {})
    ha_number.NumberMode = types.SimpleNamespace(SLIDER="slider", BOX="box")

    ha_select = types.ModuleType("homeassistant.components.select")
    ha_select.SelectEntity = type("SelectEntity", (_BaseEntity,), {})

    ha_button = types.ModuleType("homeassistant.components.button")
    ha_button.ButtonEntity = type("ButtonEntity", (_BaseEntity,), {})

    ha_sensor = types.ModuleType("homeassistant.components.sensor")
    ha_sensor.SensorEntity = type("SensorEntity", (_BaseEntity,), {})
    ha_sensor.SensorDeviceClass = types.SimpleNamespace(
        BATTERY="battery",
        TEMPERATURE="temperature",
        VOLTAGE="voltage",
        SIGNAL_STRENGTH="signal_strength",
        DURATION="duration",
    )
    ha_sensor.SensorStateClass = types.SimpleNamespace(
        MEASUREMENT="measurement",
        TOTAL_INCREASING="total_increasing",
    )

    ha_binary = types.ModuleType("homeassistant.components.binary_sensor")
    ha_binary.BinarySensorEntity = type("BinarySensorEntity", (_BaseEntity,), {})
    ha_binary.BinarySensorDeviceClass = types.SimpleNamespace(
        CONNECTIVITY="connectivity",
        BATTERY_CHARGING="battery_charging",
        LOCK="lock",
        PROBLEM="problem",
    )

    ha_util = types.ModuleType("homeassistant.util")
    ha_dt = types.ModuleType("homeassistant.util.dt")
    ha_dt.utcnow = lambda: datetime.now(timezone.utc)

    sys.modules["homeassistant"] = ha
    sys.modules["homeassistant.const"] = ha_const
    sys.modules["homeassistant.core"] = ha_core
    sys.modules["homeassistant.exceptions"] = ha_exc
    sys.modules["homeassistant.config_entries"] = ha_cfg
    sys.modules["homeassistant.helpers"] = ha_helpers
    sys.modules["homeassistant.helpers.device_registry"] = ha_dev_reg
    sys.modules["homeassistant.helpers.entity"] = ha_entity
    sys.modules["homeassistant.helpers.entity_platform"] = ha_ep
    sys.modules["homeassistant.components"] = ha_components
    sys.modules["homeassistant.components.http"] = ha_http
    sys.modules["homeassistant.components.switch"] = ha_switch
    sys.modules["homeassistant.components.number"] = ha_number
    sys.modules["homeassistant.components.select"] = ha_select
    sys.modules["homeassistant.components.button"] = ha_button
    sys.modules["homeassistant.components.sensor"] = ha_sensor
    sys.modules["homeassistant.components.binary_sensor"] = ha_binary
    sys.modules["homeassistant.util"] = ha_util
    sys.modules["homeassistant.util.dt"] = ha_dt


_install_stubs()
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "custom_components"))

from droidbridge.binary_sensor import _BINARY_SENSOR_SPECS, DroidBridgeBinarySensor  # noqa: E402
from droidbridge.config_flow import normalize_device_id  # noqa: E402
from droidbridge.const import DOMAIN  # noqa: E402
from droidbridge.coordinator import DroidBridgeCommandError, DroidBridgeCoordinator  # noqa: E402
from droidbridge.sensor import _SENSOR_SPECS, DroidBridgeSensor  # noqa: E402
from droidbridge.switch import _SWITCH_SPECS, DroidBridgeSwitch  # noqa: E402
from droidbridge.websocket_view import DroidBridgeWebSocketView  # noqa: E402


class _FakeEntry:
    entry_id = "entry_tab"
    data = {
        "device_id": "tab_a9_plus",
        "device_name": "Galaxy Tab A9+",
        "token": "super-secret-device-token-123",
    }


class _FakeHass:
    def __init__(self) -> None:
        self.data: dict = {}


class _FakeWebSocket:
    def __init__(self) -> None:
        self.sent: list[dict] = []
        self.closed: bool = False
        self.close_args: tuple | None = None

    async def send_str(self, raw: str) -> None:
        self.sent.append(json.loads(raw))

    async def close(self, code: int = 1000, message: bytes = b"") -> None:
        self.closed = True
        self.close_args = (code, message)


class DroidBridgeIntegrationTests(unittest.IsolatedAsyncioTestCase):
    def test_normalize_device_id_and_verify_token(self) -> None:
        self.assertEqual(normalize_device_id("  Tab-A9+ "), "tab_a9")
        self.assertEqual(normalize_device_id("SM-G990U"), "sm_g990u")
        self.assertEqual(normalize_device_id("   "), "")

        coord = DroidBridgeCoordinator(_FakeHass(), _FakeEntry())
        self.assertTrue(coord.verify_token("super-secret-device-token-123"))
        self.assertFalse(coord.verify_token("wrong-token"))
        self.assertFalse(coord.verify_token(None))
        self.assertFalse(coord.verify_token(""))

    async def test_hello_state_and_ping_frames(self) -> None:
        coord = DroidBridgeCoordinator(_FakeHass(), _FakeEntry())
        ws = _FakeWebSocket()
        await coord.async_attach_websocket(ws)

        await coord.async_process_raw_message(
            ws,
            json.dumps(
                {
                    "type": "hello",
                    "protocol": 1,
                    "device_id": "tab_a9_plus",
                    "model": "SM-X210",
                    "manufacturer": "samsung",
                    "android_version": "15",
                    "app_version": "0.1.0",
                    "transport": "lan",
                    "capabilities": {"screen_wake": True, "blackout": True},
                }
            ),
        )

        self.assertTrue(coord.online)
        self.assertEqual(coord.active_transport, "lan")
        self.assertEqual(coord.device_meta["model"], "SM-X210")
        self.assertEqual(ws.sent[-1]["type"], "hello_ack")

        await coord.async_process_raw_message(
            ws,
            json.dumps(
                {
                    "type": "state",
                    "transport": "remote",
                    "transport_mode": "remote_auto",
                    "screen_on": True,
                    "device_locked": False,
                    "battery_level": 84,
                    "brightness": 65,
                }
            ),
        )
        self.assertEqual(coord.active_transport, "remote")
        self.assertEqual(coord.state["battery_level"], 84)
        self.assertEqual(coord.state["brightness"], 65)

        await coord.async_process_raw_message(
            ws,
            json.dumps({"type": "ping", "ts": "2026-12-09T07:50:00Z"}),
        )
        self.assertEqual(ws.sent[-1]["type"], "pong")
        self.assertEqual(ws.sent[-1]["ts"], "2026-12-09T07:50:00Z")

    async def test_send_command_happy_error_timeout_and_offline(self) -> None:
        coord = DroidBridgeCoordinator(_FakeHass(), _FakeEntry())

        with self.assertRaises(DroidBridgeCommandError):
            await coord.async_send_command("screen_wake")

        ws = _FakeWebSocket()
        await coord.async_attach_websocket(ws)
        await coord.async_process_raw_message(
            ws, json.dumps({"type": "hello", "transport": "lan"})
        )

        # Happy path: cmd -> optimistic update after ok cmd_ack
        task = asyncio.create_task(coord.async_send_command("set_brightness", {"value": 42}))
        await asyncio.sleep(0)
        cmd_msg = ws.sent[-1]
        self.assertEqual(cmd_msg["type"], "cmd")
        self.assertEqual(cmd_msg["action"], "set_brightness")

        await coord.async_process_raw_message(
            ws,
            json.dumps(
                {
                    "type": "cmd_ack",
                    "id": cmd_msg["id"],
                    "action": "set_brightness",
                    "ok": True,
                    "error": None,
                }
            ),
        )
        ack = await task
        self.assertTrue(ack["ok"])
        self.assertEqual(coord.state["brightness"], 42)
        self.assertEqual(coord.state["last_command"], "set_brightness: ok")
        self.assertEqual(coord._pending_cmds, {})

        # Error cmd_ack path
        err_task = asyncio.create_task(coord.async_send_command("screen_sleep"))
        await asyncio.sleep(0)
        err_cmd = ws.sent[-1]
        await coord.async_process_raw_message(
            ws,
            json.dumps(
                {
                    "type": "cmd_ack",
                    "id": err_cmd["id"],
                    "action": "screen_sleep",
                    "ok": False,
                    "error": "Device Admin not active",
                }
            ),
        )
        err_ack = await err_task
        self.assertFalse(err_ack["ok"])
        self.assertEqual(err_ack["error"], "Device Admin not active")
        self.assertEqual(coord._pending_cmds, {})

        # Timeout cleans up pending command
        with self.assertRaises(asyncio.TimeoutError):
            await coord.async_send_command("refresh", timeout=0.02)
        self.assertEqual(coord._pending_cmds, {})

    async def test_socket_replacement_keeps_device_online(self) -> None:
        coord = DroidBridgeCoordinator(_FakeHass(), _FakeEntry())
        ws1 = _FakeWebSocket()
        ws2 = _FakeWebSocket()

        await coord.async_attach_websocket(ws1)
        await coord.async_process_raw_message(ws1, json.dumps({"type": "hello", "transport": "lan"}))
        self.assertTrue(coord.online)

        # Attach newer socket and hello before old socket finishes detaching
        await coord.async_attach_websocket(ws2)
        self.assertTrue(ws1.closed)
        await coord.async_process_raw_message(ws2, json.dumps({"type": "hello", "transport": "remote"}))
        await coord.async_detach_websocket(ws1)

        self.assertTrue(coord.online)
        self.assertEqual(coord.active_transport, "remote")

        # Detaching active socket marks offline
        await coord.async_detach_websocket(ws2)
        self.assertFalse(coord.online)
        self.assertEqual(coord.active_transport, "offline")

    def test_entity_availability_offline_vs_online(self) -> None:
        coord = DroidBridgeCoordinator(_FakeHass(), _FakeEntry())
        screen_switch = DroidBridgeSwitch(coord, _SWITCH_SPECS[0])
        connected_bs = DroidBridgeBinarySensor(
            coord, next(s for s in _BINARY_SENSOR_SPECS if s.key == "connected")
        )
        locked_bs = DroidBridgeBinarySensor(
            coord, next(s for s in _BINARY_SENSOR_SPECS if s.key == "device_locked")
        )
        transport_sensor = DroidBridgeSensor(
            coord, next(s for s in _SENSOR_SPECS if s.key == "active_transport")
        )
        last_cmd_sensor = DroidBridgeSensor(
            coord, next(s for s in _SENSOR_SPECS if s.key == "last_command")
        )

        # Offline
        self.assertFalse(screen_switch.available)
        self.assertTrue(connected_bs.available)
        self.assertFalse(connected_bs.is_on)
        self.assertTrue(transport_sensor.available)
        self.assertEqual(transport_sensor.native_value, "offline")
        self.assertTrue(last_cmd_sensor.available)

        # Online + locked
        coord.online = True
        coord.active_transport = "lan"
        coord.state = {"device_locked": True, "screen_on": False}
        self.assertTrue(screen_switch.available)
        self.assertTrue(connected_bs.is_on)
        self.assertFalse(locked_bs.is_on)  # HA LOCK: False == locked
        self.assertNotIn("wifi_ssid", {s.key for s in _SENSOR_SPECS})

    async def test_websocket_view_auth_and_lookup(self) -> None:
        hass = _FakeHass()
        coord = DroidBridgeCoordinator(hass, _FakeEntry())
        hass.data[DOMAIN] = {"entries": {"entry_tab": coord}, "by_device_id": {"tab_a9_plus": coord}}
        view = DroidBridgeWebSocketView(hass)

        req_missing = types.SimpleNamespace(headers={"Authorization": "Bearer super-secret-device-token-123"})
        resp_missing = await view.get(req_missing, "unknown_dev")
        self.assertEqual(resp_missing.status, 404)

        req_bad_auth = types.SimpleNamespace(headers={"Authorization": "Bearer wrong"})
        resp_bad = await view.get(req_bad_auth, "tab_a9_plus")
        self.assertEqual(resp_bad.status, 401)

    def test_config_flow_pairing_uri(self) -> None:
        from custom_components.droidbridge.config_flow import build_pairing_uri

        uri = build_pairing_uri(_FakeHass(), "pixel_tablet", "tok_123456789012")
        self.assertTrue(uri.startswith("droidbridge://pair?"))
        self.assertIn("device_id=pixel_tablet", uri)
        self.assertIn("token=tok_123456789012", uri)
        self.assertIn("local_url=http%3A%2F%2F10.1.1.25%3A8123", uri)
        self.assertIn("remote_url=https%3A%2F%2Fha.example.com", uri)

    async def test_stale_socket_frames_ignored_and_send_error_wrapped(self) -> None:
        coord = DroidBridgeCoordinator(_FakeHass(), _FakeEntry())
        ws1 = _FakeWebSocket()
        ws2 = _FakeWebSocket()

        await coord.async_attach_websocket(ws1)
        await coord.async_attach_websocket(ws2)

        # Stale frame from ws1 must not overwrite ws2 or state
        await coord.async_process_raw_message(
            ws1, json.dumps({"type": "hello", "transport": "lan", "model": "OLD"})
        )
        self.assertIs(coord._ws, ws2)
        self.assertNotIn("model", coord.device_meta)

        # send_str failure raises DroidBridgeCommandError
        await coord.async_process_raw_message(
            ws2, json.dumps({"type": "hello", "transport": "lan", "model": "SM-X210"})
        )

        async def _broken_send(_raw: str) -> None:
            raise ConnectionResetError("socket closed")

        ws2.send_str = _broken_send  # type: ignore[method-assign]
        with self.assertRaises(DroidBridgeCommandError):
            await coord.async_send_command("refresh")
        self.assertEqual(coord._pending_cmds, {})

    def test_device_info_updates_after_hello_and_resolve_coordinator(self) -> None:
        from custom_components.droidbridge import _resolve_coordinator

        hass = _FakeHass()
        coord = DroidBridgeCoordinator(hass, _FakeEntry())
        hass.data[DOMAIN] = {
            "entries": {"entry_tab": coord},
            "by_device_id": {"tab_a9_plus": coord},
        }

        self.assertIs(_resolve_coordinator(hass), coord)
        self.assertIs(_resolve_coordinator(hass, device_id="tab_a9_plus"), coord)
        self.assertIsNone(_resolve_coordinator(hass, device_id="nonexistent_device"))
        self.assertIsNone(_resolve_coordinator(hass, entry_id="nonexistent_entry"))

        screen_switch = DroidBridgeSwitch(coord, _SWITCH_SPECS[0])
        self.assertEqual(screen_switch.device_info["model"], "Android Panel")
        coord.device_meta["model"] = "SM-X210"
        self.assertEqual(screen_switch.device_info["model"], "SM-X210")
