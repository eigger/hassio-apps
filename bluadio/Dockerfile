ARG BUILD_FROM=ghcr.io/hassio-addons/debian-base:9.6.0
FROM ghcr.io/astral-sh/uv:0.12.5 AS uv
# hadolint ignore=DL3006
FROM ${BUILD_FROM} AS builder
COPY --from=uv /uv /usr/local/bin/uv
ARG BLUADIO_COMMIT=46d9e74001f9bc6ce91c3c8f9d0f73b6ab87679b
ARG BLUADIO_SHA256=24b5728cd33e20bfe6956d5e5c77b0404a14d2a9ad3df35b01aed470d18d211d
SHELL ["/bin/bash", "-o", "pipefail", "-c"]
WORKDIR /build
RUN apt-get update \
  && apt-get install -y --no-install-recommends python3 patch \
  && rm -rf /var/lib/apt/lists/* \
  && curl -fsSL "https://codeload.github.com/eigger/bluadio/tar.gz/${BLUADIO_COMMIT}" -o /tmp/source.tar.gz \
  && printf '%s  /tmp/source.tar.gz\n' "${BLUADIO_SHA256}" | sha256sum -c - \
  && tar -xzf /tmp/source.tar.gz --strip-components=1
COPY bridge/haos_audio.py src/bluadio/
COPY bridge/player.patch tests/test_host_audio.py /tmp/
RUN patch -p1 < /tmp/player.patch \
  && UV_PROJECT_ENVIRONMENT=/opt/bluadio uv sync --python /usr/bin/python3 --no-python-downloads --frozen --no-dev --no-editable \
  && /opt/bluadio/bin/python /tmp/test_host_audio.py \
  && /opt/bluadio/bin/bluadio --help >/dev/null

# hadolint ignore=DL3006
FROM ${BUILD_FROM}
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
    pulseaudio-utils \
    python3 \
    wireplumber \
  && rm -rf /var/lib/apt/lists/*

COPY --from=builder /opt/bluadio /opt/bluadio
COPY --from=builder /build/LICENSE /build/THIRD_PARTY.md /usr/share/doc/bluadio/
RUN ln -s /opt/bluadio/bin/bluadio /usr/local/bin/bluadio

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
