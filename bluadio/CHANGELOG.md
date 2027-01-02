# Changelog

## 0.18.0

- Follow upstream to `bluadio` **0.18.0**

## 0.16.1

- Follow upstream to `bluadio` **0.16.1**
- Base image `9.6.0` → **`9.7.0`**

## 0.16.0.2

- Use HAOS A2DP outputs by default to avoid competing Bluetooth audio servers. Playback stops if the selected output disappears.
- Disable `use_host_audio` and restart to restore direct Bluetooth audio, headset microphones and manual codec selection.

## 0.16.0.1

- Marked app as `stage: experimental` so Home Assistant shows the experimental badge
- Added `udev` and `full_access` hardware flags for Bluetooth HID (`/dev/input/event*`) and wired ALSA outputs (`/dev/snd/*`) when Protection mode is turned off
- Installed `alsa-ucm-conf` for improved ALSA card profile detection
- Added configurable options (`port`, `log_level`, `enable_wired_audio`, `enable_headset_mic`) with English and Korean translations
- Displayed the active HTTPS port and Protection mode hint in the Ingress panel

## 0.16.0

- Initial experimental packaging of official `eigger/bluadio` **0.16.0** release binaries (`aarch64` and `amd64`) on `ghcr.io/hassio-addons/debian-base:9.6.0`
- Bundled headless PipeWire, WirePlumber (`monitor.bluez.seat-monitoring` disabled), and MPV
- Added minimal Ingress panel for status checks, one-time pairing code generation, and access revocation
