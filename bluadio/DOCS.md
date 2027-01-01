# Bluadio

Play Home Assistant media on Bluetooth speakers through this host's Bluetooth adapter using the official [eigger/bluadio](https://github.com/eigger/bluadio) `0.16.0` release binary, PipeWire, WirePlumber, and MPV.

## Experimental status

This app is experimental on Home Assistant OS:

- It connects to the host's BlueZ daemon over `host_dbus: true` (no second `bluetoothd` is started) and runs its own headless PipeWire + WirePlumber session inside the app container.
- Home Assistant OS's built-in `hassio_audio` (PulseAudio) and Home Assistant Core's Bluetooth integration also talk to the same host BlueZ daemon. Real-device testing is required to confirm A2DP pairing, connection, and playback work without conflict on your hardware.
- If your adapter conflicts with HAOS audio or Bluetooth, keep using an external Linux host (SBC) running Bluadio instead.

## How to use

1. Start the **Bluadio** app.
2. Open the **Bluadio** entry in the Home Assistant sidebar (Ingress).
3. Check that **SQLite**, **TLS**, **Bluetooth backend**, and **Audio backend** report ready and confirm at least one adapter appears.
4. Click **Generate pairing code** to display the HTTPS address, SHA-256 fingerprint, and one-time code (valid for 10 minutes). Pairing codes are never written to app logs.
5. Install the [hass-bluadio](https://github.com/eigger/hass-bluadio) integration via HACS, restart Home Assistant, and add **Bluadio** under **Settings → Devices & services**.
6. Verify the HTTPS address and SHA-256 fingerprint match the sidebar panel, enter the one-time code, and add your speaker.

## Security and networking

- **`host_network: true`**: Bluadio listens on TCP port `8787` (HTTPS with a pinned self-signed certificate and Bearer token) and advertises `_bluadio._tcp.local.` over mDNS on your LAN. Keep port `8787` on a trusted local network.
- **Ingress panel (`8788`)**: Accepts requests only from the Home Assistant Supervisor proxy (`172.30.32.2`) and loopback. State-changing actions (`enroll`, `revoke`) require the `X-Requested-With: bluadio-ingress` header.
- **Revoking access**: Click **Revoke access** in the sidebar panel to invalidate the current token and any active pairing code, then generate a new code to pair again.

## Data and backups

- Bluadio identity, SQLite database, and TLS certificate are persisted in `/data/bluadio` (mode `0700`; database and private key mode `0600`).
- Bluetooth OS pairings (bonds) are stored by the host BlueZ daemon under `/var/lib/bluetooth`, **outside** `/data`. Restoring an app backup does not restore host Bluetooth bonds.
- Self-update is disabled; update this app through Home Assistant Supervisor.

## Requirements

- `aarch64` or `amd64` host
- A Bluetooth adapter supporting Classic (BR/EDR) and A2DP
- The [hass-bluadio](https://github.com/eigger/hass-bluadio) Home Assistant integration
