#!/usr/bin/env bash
# Build the app image from a clean tree and boot it with NO network.
# Usage: scripts/offline-check.sh [port] [health-path]
set -euo pipefail
PORT="${1:-8080}"
HEALTH="${2:-/health}"
IMAGE="dark-factory-app:check"
NAME="df-offline-check"

docker build -t "$IMAGE" app
docker rm -f "$NAME" >/dev/null 2>&1 || true
docker run -d --name "$NAME" --network none "$IMAGE"

# Probe from inside the container (no network namespace to reach from outside).
for i in $(seq 1 30); do
  if docker exec "$NAME" sh -c "wget -qO- http://127.0.0.1:${PORT}${HEALTH} || curl -fsS http://127.0.0.1:${PORT}${HEALTH}" >/dev/null 2>&1; then
    echo "GREEN: service healthy with --network none after ${i}s"
    docker rm -f "$NAME" >/dev/null
    exit 0
  fi
  sleep 1
done
echo "RED: service did not become healthy"; docker logs "$NAME" | tail -50
docker rm -f "$NAME" >/dev/null
exit 1
