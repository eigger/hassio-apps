#!/command/with-contenv bashio
# ==============================================================================
# Bluadio app: prepare private data and runtime directories
# ==============================================================================
set -euo pipefail

bashio::log.info "Preparing Bluadio directories"

mkdir -p /data/bluadio /run/bluadio
chown root:root /data/bluadio /run/bluadio
chmod 0700 /data/bluadio /run/bluadio

mkdir -p /var/run/s6/container_environment
printf '%s' '/run/bluadio' > /var/run/s6/container_environment/XDG_RUNTIME_DIR
printf '%s' '/run/bluadio' > /var/run/s6/container_environment/PIPEWIRE_RUNTIME_DIR

bashio::log.info "Setup complete"
