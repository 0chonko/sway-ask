#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.."

case "${2:-}" in
  sway|hyprland|plasma) desktop=$2 ;;
  *) printf 'Usage: %s {start|stop|shell|test} {sway|hyprland|plasma}\n' "$0" >&2; exit 2 ;;
esac
name="sway-ask-lab-$desktop"
case "$1" in
  start|test)
    if [[ "$1" == test ]]; then
      name="$name-test-$$"
    elif docker container inspect "$name" >/dev/null 2>&1; then
      docker start "$name"
      exit
    fi
    docker build --target "$desktop" -t "sway-ask-lab:$desktop" -f tests/desktops/Dockerfile .
    devices=()
    if [[ "$desktop" == hyprland ]]; then
      render_node=${SWAY_ASK_LAB_RENDER_NODE:-/dev/dri/renderD128}
      if [[ ! -c "$render_node" ]]; then
        printf 'Hyprland needs a DRM render node: %s\n' "$render_node" >&2
        exit 1
      fi
      devices=(--device "$render_node:/dev/dri/renderD128" --group-add "$(stat -c %g "$render_node")")
    fi
    docker run -d --name "$name" --user lab --network none \
      "${devices[@]}" \
      --security-opt label=disable --init \
      -e HOME=/tmp/lab -e XDG_RUNTIME_DIR=/run/sway-ask-lab \
      --tmpfs /run/sway-ask-lab:uid=1000,gid=1000,mode=0700 \
      --mount "type=bind,source=$PWD,target=/src,readonly" \
      -w /src "sway-ask-lab:$desktop" bash tests/desktops/session.sh "$desktop"
    if [[ "$1" == test ]]; then
      trap 'docker rm -f "$name" >/dev/null' EXIT
      if ! docker exec "$name" python3 -m tests.desktops.smoke "$desktop"; then
        artifacts=${SWAY_TEST_ARTIFACTS:-sway-test-artifacts}
        mkdir -p "$artifacts"
        docker logs "$name" >"$artifacts/$desktop.log" 2>&1
        exit 1
      fi
    fi
    ;;
  stop) docker stop "$name" ;;
  shell) docker exec -it "$name" bash ;;
  *) printf 'Unknown command: %s\n' "$1" >&2; exit 2 ;;
esac
