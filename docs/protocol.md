# DroidBridge WebSocket Protocol (v1)

DroidBridge uses a phone-initiated persistent WebSocket mounted directly inside Home Assistant's HTTP server (`HomeAssistantView`), requiring zero extra ports or external brokers.

## Connection & Authentication

- **Endpoint:** `ws(s)://<ha_host>/api/droidbridge/ws/<device_id>`
- **Headers:**
  - `Authorization: Bearer <device_token>` (or `X-DroidBridge-Token: <device_token>`)
- **HTTP Errors:**
  - `404 Unknown DroidBridge device` if `<device_id>` is not configured in HA.
  - `401 Unauthorized` if the bearer token fails verification.
- **Heartbeat:** WebSocket native ping/pong (`heartbeat=30.0` on HA, `pingInterval=25s` on Android), plus optional JSON `{"type":"ping","ts":"..."}` → `{"type":"pong","ts":"..."}`.

## Frames

### 1. Phone → HA: `hello`

Sent immediately after WebSocket open:

```json
{
  "type": "hello",
  "protocol": 1,
  "device_id": "tab_a9_plus",
  "device_name": "Galaxy Tab A9+",
  "model": "SM-X210",
  "manufacturer": "samsung",
  "android_version": "15",
  "app_version": "0.1.0",
  "transport": "lan",
  "capabilities": {
    "screen_wake": true,
    "screen_sleep": true,
    "blackout": true,
    "keep_awake": true,
    "brightness": true,
    "media_volume": true,
    "dnd": true,
    "launch_app": true,
    "tts": true,
    "chime": true,
    "routine_trigger": true
  }
}
```

### 2. HA → Phone: `hello_ack`

```json
{
  "type": "hello_ack",
  "protocol": 1,
  "server_time": "2026-12-09T07:45:00+00:00",
  "heartbeat_interval_s": 30
}
```

### 3. Phone → HA: `state`

Pushed on connect, after every command execution, and on significant device events (screen, battery/charging, network):

```json
{
  "type": "state",
  "ts": "2026-12-09T07:45:01+00:00",
  "transport": "lan",
  "transport_mode": "lan_only",
  "screen_on": true,
  "device_locked": false,
  "blackout": false,
  "keep_awake": true,
  "brightness": 65,
  "auto_brightness": false,
  "media_volume": 40,
  "screen_timeout_s": 300,
  "dnd": false,
  "battery_level": 84,
  "battery_temp_c": 31.2,
  "battery_voltage_v": 4.18,
  "charging": true,
  "charging_state": "ac",
  "wifi_ssid": "HomeWiFi",
  "wifi_rssi_dbm": -52,
  "ip_address": "10.1.1.205",
  "foreground_app": "net.oxog.phonebox.deskpanel",
  "pinned_app": "net.oxog.phonebox.deskpanel",
  "uptime_s": 42150,
  "local_http_enabled": true,
  "local_http_port": 8771,
  "permissions": {
    "device_admin": true,
    "write_settings": true,
    "overlay": true,
    "dnd_policy": true,
    "battery_unrestricted": true,
    "notifications": true,
    "usage_stats": false
  },
  "permission_problem": false,
  "last_command": "screen_wake: ok"
}
```

### 4. HA → Phone: `cmd`

```json
{
  "type": "cmd",
  "id": "cmd_a1b2c3d4e5f6",
  "action": "set_brightness",
  "params": {
    "value": 65
  }
}
```

Supported actions:
- `screen_wake` (`launch_pinned`: bool)
- `screen_sleep` (`{}`)
- `set_blackout` (`enabled`: bool)
- `set_keep_awake` (`enabled`: bool)
- `set_brightness` (`value`: 0..100)
- `set_auto_brightness` (`enabled`: bool)
- `set_media_volume` (`value`: 0..100)
- `set_screen_timeout` (`seconds`: 15..1800)
- `set_dnd` (`enabled`: bool)
- `set_transport_mode` (`mode`: `"lan_only"` | `"remote_auto"`)
- `launch_app` (`package_name`?: str, `url`?: str)
- `speak_tts` (`message`: str, `volume`?: int)
- `play_chime` (`tone`?: str, `volume`?: int)
- `trigger_routine` (`tag`: str, `title`?: str, `body`?: str)
- `refresh` (`{}`)

### 5. Phone → HA: `cmd_ack`

```json
{
  "type": "cmd_ack",
  "id": "cmd_a1b2c3d4e5f6",
  "action": "set_brightness",
  "ok": true,
  "error": null
}
```

## Pairing URI Format

```text
droidbridge://pair?device_id=<id>&token=<token>&local_url=<url>&remote_url=<url>
```
