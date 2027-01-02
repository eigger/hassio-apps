# Bluadio (Home Assistant App)

Packages [Bluadio](https://github.com/eigger/bluadio) with an app-specific playback bridge together with PipeWire, WirePlumber, and MPV to play Home Assistant media on Bluetooth speakers, headsets, or wired outputs through this host.

> **Experimental (`stage: experimental`):** On Home Assistant OS, the app uses the A2DP output provided by the host audio server by default. Test playback on your hardware.

## Install

1. **Settings → Apps → ⋮ → Repositories** → add `https://github.com/eigger/hassio-apps`
2. Install **Bluadio** and start it
3. *(Optional)* To use Bluetooth HID input (`/dev/input/event*`) or wired ALSA audio (`/dev/snd/*`), turn off **Protection mode** in the app Info tab and restart
4. Open **Bluadio** in the sidebar (Ingress) and click **Generate pairing code**
5. Install the [hass-bluadio](https://github.com/eigger/hass-bluadio) integration through HACS and restart Home Assistant
6. Under **Settings → Devices & services**, add **Bluadio**, verify the HTTPS address and SHA-256 fingerprint against the panel, and submit the one-time code

## Options

- `use_host_audio` (default `true`): Route Bluetooth playback through HAOS. Turn off and restart to restore direct WirePlumber Bluetooth, including microphone and codec controls.
- `port` (default `8787`): TCP port for the HTTPS API
- `log_level` (default `info`): App, PipeWire, and WirePlumber log verbosity
- `enable_wired_audio` (default `true`): Enable ALSA wired outputs (`USB DAC`, `AUX`, `HDMI`)
- `enable_headset_mic` (default `true`): Enable HFP/HSP headset microphone roles in WirePlumber

## Architecture

Supports both `aarch64` and `amd64`, building from a SHA-256 verified source archive with locked runtime dependencies. The playback patch applies only inside the app image.

## Packaging notes

- Base image: `ghcr.io/hassio-addons/debian-base` (Debian 13 / Trixie, glibc 2.41)
- Uses `host_dbus: true` (connects to host BlueZ; does not run a second `bluetoothd`), `host_network: true`, `udev: true`, `full_access: true`, and `audio: true`
- Installs `alsa-ucm-conf` alongside PipeWire, WirePlumber, `libspa-0.2-bluetooth`, and MPV
- Runs an internal PipeWire + WirePlumber session with `monitor.bluez.seat-monitoring` disabled
- Self-update is automatically disabled because data lives under `/data/bluadio`; updates are managed by Supervisor
- Bluetooth pairings (bonds) live on the host outside `/data`
