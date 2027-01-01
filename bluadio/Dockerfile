ARG BUILD_FROM=ghcr.io/hassio-addons/debian-base:9.6.0
# hadolint ignore=DL3006
FROM ${BUILD_FROM}

ARG BLUADIO_VERSION=0.16.0
ARG BLUADIO_SHA256_ARM64=414c99245de8fc832f7781856d442ed82ccff4e3c308a0631a0e878c9b28a2f0
ARG BLUADIO_SHA256_X86_64=e3652ae8d35216592cf133168f6795dbba34f062e7d56e28c56c6ea019f40f8e

ENV XDG_RUNTIME_DIR=/run/bluadio

SHELL ["/bin/bash", "-o", "pipefail", "-c"]

RUN apt-get update \
  && apt-get install -y --no-install-recommends \
    alsa-ucm-conf \
    ca-certificates \
    libspa-0.2-bluetooth \
    mpv \
    openssl \
    pipewire \
    pipewire-bin \
    python3 \
    wireplumber \
  && rm -rf /var/lib/apt/lists/*

RUN case "$(uname -m)" in \
    aarch64) \
      BLUADIO_ARCH="arm64"; \
      BLUADIO_SHA256="${BLUADIO_SHA256_ARM64}"; \
      ;; \
    x86_64) \
      BLUADIO_ARCH="x86_64"; \
      BLUADIO_SHA256="${BLUADIO_SHA256_X86_64}"; \
      ;; \
    *) \
      echo "Unsupported architecture: $(uname -m)" >&2; \
      exit 1; \
      ;; \
  esac \
  && mkdir -p /tmp/bluadio /usr/share/doc/bluadio \
  && curl -fsSL \
    "https://github.com/eigger/bluadio/releases/download/v${BLUADIO_VERSION}/bluadio-${BLUADIO_VERSION}-linux-${BLUADIO_ARCH}.tar.gz" \
    -o /tmp/bluadio.tar.gz \
  && printf '%s  /tmp/bluadio.tar.gz\n' "${BLUADIO_SHA256}" | sha256sum -c - \
  && tar -xzf /tmp/bluadio.tar.gz -C /tmp/bluadio \
  && install -m 0755 /tmp/bluadio/bluadio /usr/local/bin/bluadio \
  && install -m 0644 /tmp/bluadio/LICENSE /tmp/bluadio/THIRD_PARTY_LICENSES.txt /usr/share/doc/bluadio/ \
  && rm -rf /tmp/bluadio /tmp/bluadio.tar.gz

COPY rootfs /

RUN chmod 0755 \
    /etc/cont-init.d/10-setup.sh \
    /etc/services.d/pipewire/run \
    /etc/services.d/pipewire/finish \
    /etc/services.d/wireplumber/run \
    /etc/services.d/wireplumber/finish \
    /etc/services.d/bluadio/run \
    /etc/services.d/bluadio/finish \
    /etc/services.d/ingress/run \
    /usr/local/bin/bluadio-ingress

ARG BUILD_ARCH
ARG BUILD_DATE
ARG BUILD_DESCRIPTION
ARG BUILD_NAME
ARG BUILD_REF
ARG BUILD_REPOSITORY
ARG BUILD_VERSION

LABEL \
  io.hass.name="${BUILD_NAME}" \
  io.hass.description="${BUILD_DESCRIPTION}" \
  io.hass.arch="${BUILD_ARCH}" \
  io.hass.type="addon" \
  io.hass.version=${BUILD_VERSION} \
  maintainer="eigger" \
  org.opencontainers.image.title="${BUILD_NAME}" \
  org.opencontainers.image.description="${BUILD_DESCRIPTION}" \
  org.opencontainers.image.source="https://github.com/${BUILD_REPOSITORY}" \
  org.opencontainers.image.created=${BUILD_DATE} \
  org.opencontainers.image.revision=${BUILD_REF} \
  org.opencontainers.image.version=${BUILD_VERSION}
