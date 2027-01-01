# Bluadio (Home Assistant App)

Packages the official [eigger/bluadio](https://github.com/eigger/bluadio) Linux release binary together with PipeWire, WirePlumber, and MPV to play Home Assistant media on Bluetooth speakers, headsets, or wired outputs through this host.

> **Experimental (`stage: experimental`):** On Home Assistant OS, PipeWire/WirePlumber shares the host's BlueZ daemon with `hassio_audio` (PulseAudio) and Home Assistant's built-in Bluetooth integration. A2DP coexistence and playback must be verified on real hardware before relying on it.

## Install

1. **Settings → Apps → ⋮ → Repositories** → add `https://github.com/eigger/hassio-apps`
2. Install **Bluadio** and start it
3. *(Optional)* To use Bluetooth HID input (`/dev/input/event*`) or wired ALSA audio (`/dev/snd/*`), turn off **Protection mode** in the app Info tab and restart
4. Open **Bluadio** in the sidebar (Ingress) and click **Generate pairing code**
5. Install the [hass-bluadio](https://github.com/eigger/hass-bluadio) integration through HACS and restart Home Assistant
6. Under **Settings → Devices & services**, add **Bluadio**, verify the HTTPS address and SHA-256 fingerprint against the panel, and submit the one-time code

## Options

- `port` (default `8787`): TCP port for the HTTPS API
- `log_level` (default `info`): App, PipeWire, and WirePlumber log verbosity
- `enable_wired_audio` (default `true`): Enable ALSA wired outputs (`USB DAC`, `AUX`, `HDMI`)
- `enable_headset_mic` (default `true`): Enable HFP/HSP headset microphone roles in WirePlumber

## Architecture

Supports both `aarch64` and `amd64`, using the official release archives verified by SHA-256 checksum during image build.

## Packaging notes

- Base image: `ghcr.io/hassio-addons/debian-base` (Debian 13 / Trixie, glibc 2.41)
- Uses `host_dbus: true` (connects to host BlueZ; does not run a second `bluetoothd`), `host_network: true`, `udev: true`, `usb: true`, and `full_access: true` (does **not** set `audio: true`)
- Installs `alsa-ucm-conf` alongside PipeWire, WirePlumber, `libspa-0.2-bluetooth`, and MPV
- Runs an internal PipeWire + WirePlumber session with `monitor.bluez.seat-monitoring` disabled
- Self-update is automatically disabled because data lives under `/data/bluadio`; updates are managed by Supervisor
- Bluetooth pairings (bonds) live on the host outside `/data`
