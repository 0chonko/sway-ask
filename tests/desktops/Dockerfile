FROM debian:trixie-slim AS keys
RUN apt-get update && apt-get install -y --no-install-recommends \
    ca-certificates curl gcc libc6-dev libwayland-dev libxkbcommon-dev wayland-protocols
WORKDIR /build
COPY tests/desktops/keys.c .
RUN curl -fsSLo fake-input.xml https://raw.githubusercontent.com/KDE/plasma-wayland-protocols/v1.19.0/src/protocols/fake-input.xml \
    && curl -fsSLo virtual-keyboard.xml https://raw.githubusercontent.com/atx/wtype/v0.4/protocol/virtual-keyboard-unstable-v1.xml \
    && for protocol in fake-input virtual-keyboard; do \
        wayland-scanner client-header "$protocol.xml" "$protocol.h" \
        && wayland-scanner private-code "$protocol.xml" "$protocol.c" || exit; \
    done \
    && gcc -o lab-keys keys.c fake-input.c virtual-keyboard.c -lwayland-client -lxkbcommon

FROM debian:trixie-slim AS sway
RUN apt-get update && apt-get install -y --no-install-recommends \
    sway foot wtype jq dbus python3 python3-prompt-toolkit fonts-dejavu-mono \
    && rm -rf /var/lib/apt/lists/* && useradd -u 1000 -d /tmp/lab lab

FROM archlinux:base AS hyprland
RUN pacman -Syu --noconfirm --needed \
    sway hyprland foot wtype jq dbus python python-prompt_toolkit ttf-dejavu mesa
# Aquamarine 0.16 binds xdg-shell v6 even when the parent advertises v5.
RUN pacman -S --noconfirm --needed gcc meson ninja pkgconf wayland-protocols curl \
    && curl -fsSL https://codeload.github.com/swaywm/sway/tar.gz/refs/tags/1.12 | tar -xz -C /tmp \
    && sed -i 's/^#define SWAY_XDG_SHELL_VERSION 5$/#define SWAY_XDG_SHELL_VERSION 6/' /tmp/sway-1.12/sway/server.c \
    && meson setup /tmp/sway-build /tmp/sway-1.12 -Dman-pages=disabled -Dtray=disabled -Dwerror=false \
    && ninja -C /tmp/sway-build sway/sway \
    && install /tmp/sway-build/sway/sway /usr/local/bin/sway \
    && rm -rf /tmp/sway-1.12 /tmp/sway-build \
    && pacman -Scc --noconfirm && useradd -u 1000 -d /tmp/lab lab \
    && if [ -n "$(getcap "$(command -v sway)")" ]; then setcap -r "$(command -v sway)"; fi
COPY --from=keys /build/lab-keys /usr/local/bin/

FROM fedora:44 AS plasma
RUN dnf -y install sway kwin-wayland plasma-workspace foot wtype jq dbus-daemon \
    python3 python3-prompt-toolkit python3-dbus python3-gobject-base \
    dejavu-sans-mono-fonts mesa-dri-drivers shadow-utils \
    && dnf clean all && setcap -r "$(command -v sway)" && useradd -u 1000 -d /tmp/lab lab
RUN if [ -n "$(getcap "$(command -v kwin_wayland)")" ]; then setcap -r "$(command -v kwin_wayland)"; fi
COPY --from=keys /build/lab-keys /usr/local/bin/
