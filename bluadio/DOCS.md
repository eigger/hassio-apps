# Bluadio

Play Home Assistant media on Bluetooth speakers, headsets, or wired outputs through this host using the official [eigger/bluadio](https://github.com/eigger/bluadio) release binary, PipeWire, WirePlumber, and MPV.

## Experimental status

This app is marked `stage: experimental` on Home Assistant OS:

- It connects to the host's BlueZ daemon over `host_dbus: true` (no second `bluetoothd` is started) and runs its own headless PipeWire + WirePlumber session inside the app container.
- Home Assistant OS's built-in `hassio_audio` (PulseAudio) and Home Assistant Core's Bluetooth integration also talk to the same host BlueZ daemon. Real-device testing is required to confirm A2DP pairing, connection, and playback work without conflict on your hardware.
- If your adapter conflicts with HAOS audio or Bluetooth, keep using an external Linux host (SBC) running Bluadio instead.

## How to use

1. Start the **Bluadio** app.
2. *(Optional, for Bluetooth HID / wired audio)* Open the app **Info** tab, turn off **Protection mode**, and restart the app.
3. Open the **Bluadio** entry in the Home Assistant sidebar (Ingress).
4. Check that **SQLite**, **TLS**, **Bluetooth backend**, and **Audio backend** report ready, confirm the **HTTPS port**, and verify at least one adapter appears.
5. Click **Generate pairing code** to display the HTTPS address, SHA-256 fingerprint, and one-time code (valid for 10 minutes). Pairing codes are never written to app logs.
6. Install the [hass-bluadio](https://github.com/eigger/hass-bluadio) integration via HACS, restart Home Assistant, and add **Bluadio** under **Settings → Devices & services**.
7. Verify the HTTPS address and SHA-256 fingerprint match the sidebar panel, enter the one-time code, and add your speaker or device.

## Options

| Option | Default | Description |
|---|---|---|
| `port` | `8787` | Host TCP port for the Bluadio HTTPS API. Change if `8787` is already in use. |
| `log_level` | `info` | Log level (`trace`, `debug`, `info`, `notice`, `warning`, `error`, `fatal`) for the app, PipeWire, and WirePlumber. |
| `enable_wired_audio` | `true` | Expose host ALSA outputs (USB DAC, AUX, HDMI) in PipeWire/WirePlumber. Requires **Protection mode** off. Disable to avoid ALSA contention with `hassio_audio`. |
| `enable_headset_mic` | `true` | Enable HFP/HSP headset microphone roles in WirePlumber. Disable to restrict WirePlumber to A2DP-only roles (`a2dp_sink`, `a2dp_source`). |

## Hardware access & Protection mode

Home Assistant Supervisor does not provide a dedicated `config.yaml` flag for hotplugged `/dev/input/event*` nodes. This app declares `udev: true`, `usb: true`, and `full_access: true`:

- **With Protection mode ON (default):** Bluetooth D-Bus discovery/pairing and A2DP audio work without extra device access, but Bluetooth HID events (`/dev/input/event*`) and direct ALSA wired outputs (`/dev/snd/*`) are blocked.
- **With Protection mode OFF:** The container can read approved Bluetooth HID input nodes (`/dev/input/event*`) and access ALSA wired audio devices (`/dev/snd/*`). Note that `audio: true` is intentionally omitted so Supervisor does not inject PulseAudio configuration over PipeWire.
- For Bluetooth HID devices (mice, keyboards, remotes), you must also approve the device's **HID input** feature and allowed buttons/motion in the `hass-bluadio` integration options.

## Security and networking

- **`host_network: true`**: Bluadio listens on the configured TCP port (default `8787`, HTTPS with a pinned self-signed certificate and Bearer token) and advertises `_bluadio._tcp.local.` over mDNS on your LAN. Keep this port on a trusted local network.
- **Ingress panel (`8788`)**: Accepts requests only from the Home Assistant Supervisor proxy (`172.30.32.2`) and loopback. State-changing actions (`enroll`, `revoke`) require the `X-Requested-With: bluadio-ingress` header.
- **Revoking access**: Click **Revoke access** in the sidebar panel to invalidate the current token and any active pairing code, then generate a new code to pair again.

## Data and backups

- Bluadio identity, SQLite database, and TLS certificate are persisted in `/data/bluadio` (mode `0700`; database and private key mode `0600`).
- Bluetooth OS pairings (bonds) are stored by the host BlueZ daemon under `/var/lib/bluetooth`, **outside** `/data`. Restoring an app backup does not restore host Bluetooth bonds.
- Self-update is disabled; update this app through Home Assistant Supervisor.

## Requirements

- `aarch64` or `amd64` host
- A Bluetooth adapter supporting Classic (BR/EDR) and A2DP (or a wired ALSA output)
- The [hass-bluadio](https://github.com/eigger/hass-bluadio) Home Assistant integration
