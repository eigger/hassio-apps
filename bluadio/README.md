# Bluadio (Home Assistant App)

Packages the official [eigger/bluadio](https://github.com/eigger/bluadio) Linux release binary (`0.16.0`) together with PipeWire, WirePlumber, and MPV to play Home Assistant media on Bluetooth speakers using the host's Bluetooth adapter.

> **Experimental:** On Home Assistant OS, PipeWire/WirePlumber shares the host's BlueZ daemon with `hassio_audio` (PulseAudio) and Home Assistant's built-in Bluetooth integration. A2DP coexistence and playback must be verified on real hardware before relying on it.

## Install

1. **Settings → Apps → ⋮ → Repositories** → add `https://github.com/eigger/hassio-apps`
2. Install **Bluadio** and start it
3. Open **Bluadio** in the sidebar (Ingress) and click **Generate pairing code**
4. Install the [hass-bluadio](https://github.com/eigger/hass-bluadio) integration through HACS and restart Home Assistant
5. Under **Settings → Devices & services**, add **Bluadio**, verify the HTTPS address and SHA-256 fingerprint against the panel, and submit the one-time code

## Architecture

Supports both `aarch64` and `amd64`, using the official release archives verified by SHA-256 checksum during image build.

## Packaging notes

- Base image: `ghcr.io/hassio-addons/debian-base:9.6.0` (Debian 13 / Trixie, glibc 2.41)
- Uses `host_dbus: true` (connects to host BlueZ; does not run a second `bluetoothd`) and `host_network: true` (TCP port `8787` and mDNS)
- Does **not** set `audio: true` or `privileged`
- Runs an internal PipeWire + WirePlumber session with `monitor.bluez.seat-monitoring` disabled
- Self-update is automatically disabled because data lives under `/data/bluadio`; updates are managed by Supervisor
- Bluetooth pairings (bonds) live on the host outside `/data`
