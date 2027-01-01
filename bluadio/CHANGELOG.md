# Changelog

## 0.16.0.1

- Marked app as `stage: experimental` so Home Assistant shows the experimental badge
- Added `udev`, `usb`, and `full_access` hardware flags for Bluetooth HID (`/dev/input/event*`) and wired ALSA outputs (`/dev/snd/*`) when Protection mode is turned off
- Installed `alsa-ucm-conf` for improved ALSA card profile detection
- Added configurable options (`port`, `log_level`, `enable_wired_audio`, `enable_headset_mic`) with English and Korean translations
- Displayed the active HTTPS port and Protection mode hint in the Ingress panel

## 0.16.0

- Initial experimental packaging of official `eigger/bluadio` **0.16.0** release binaries (`aarch64` and `amd64`) on `ghcr.io/hassio-addons/debian-base:9.6.0`
- Bundled headless PipeWire, WirePlumber (`monitor.bluez.seat-monitoring` disabled), and MPV
- Added minimal Ingress panel for status checks, one-time pairing code generation, and access revocation
