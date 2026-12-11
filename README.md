# DroidBridge for Home Assistant

Official Home Assistant custom integration for the **[DroidBridge](https://github.com/pcmv-dev/droidbridge)** Android admin & panel control app — direct WebSocket push over your local or remote Home Assistant URL with **zero MQTT broker dependency**.

---

## Features

- **Broker-free WebSocket Push:** Exposes an authenticated per-device endpoint directly on Home Assistant (`/api/droidbridge/ws/<device_id>`). Works over local LAN URLs or your remote Home Assistant URL with automatic failover controlled from the phone.
- **Native Device Entities:**
  - **Switches:** `Screen` (wake + launch panel / lock sleep), `Blackout` (pure-black AMOLED curtain), `Keep Awake`, `Auto Brightness`, `Do Not Disturb`
  - **Numbers:** `Brightness` (`%`), `Media Volume` (`%`), `Screen Timeout` (`s`)
  - **Select:** `Transport Mode` (`lan_only` / `remote_auto`)
  - **Buttons:** `Wake & Launch Panel`, `Sleep Screen`, `Relaunch Pinned App`, `Refresh Status`
  - **Sensors:** `Battery Level`, `Battery Temperature`, `Battery Voltage`, `Charging State`, `Wi-Fi SSID`, `Wi-Fi Signal`, `IP Address`, `Active Transport`, `Foreground App`, `Uptime`, `Last Command`
  - **Binary Sensors:** `Connected`, `Charging`, `Screen On`, `Device Locked`, `Permission Problem`
- **Services:** `droidbridge.launch_app`, `droidbridge.speak_tts`, `droidbridge.play_chime`, `droidbridge.set_blackout`, `droidbridge.trigger_routine`

---

## Installation (HACS / Manual)

1. In HACS → **Custom repositories**, add `https://github.com/pcmv-dev/droidbridge-ha` with category **Integration** (or copy `custom_components/droidbridge` into your HA `/config/custom_components/` directory).
2. Restart Home Assistant.
3. Go to **Settings → Devices & Services → Add Integration → DroidBridge**.
4. Enter a `device_id` (e.g. `tab_a9_plus` or `s21_fe`), a friendly `device_name`, and copy the generated **Bearer Token** into the DroidBridge Android app.

---

## Development & Tests

```bash
python3 -m unittest discover -s tests -v
```

See [docs/protocol.md](docs/protocol.md) for the full WebSocket protocol specification.

## License

MIT — see [LICENSE](LICENSE).
