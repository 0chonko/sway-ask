#!/usr/bin/env bash
set -euo pipefail

cd -- "$(dirname -- "${BASH_SOURCE[0]}")/../.."
case "${1:-}" in
  --local) exec python3 -m unittest -v tests.sway.test_panel ;;
  '') ;;
  *) printf 'Usage: bash tests/sway/run.sh [--local]\n' >&2; exit 2 ;;
esac

image=sway-ask-ui-test
docker build -t "$image" -f tests/sway/Dockerfile .
container=$(docker create --network none "$image")
trap 'docker rm -f "$container" >/dev/null' EXIT
if docker start -a "$container"; then
  exit 0
fi

artifacts=${SWAY_TEST_ARTIFACTS:-sway-test-artifacts}
mkdir -p -- "$artifacts"
if docker cp "$container:/tmp/sway-test-artifacts/." "$artifacts/"; then
  printf 'Sway diagnostics: %s\n' "$artifacts" >&2
fi
exit 1
