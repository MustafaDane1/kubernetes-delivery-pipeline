#!/usr/bin/env bash
# Runs the k6 load test in a container, so k6 does not need to be installed.
# Usage: scripts/load-test.sh            (targets http://shortener.localhost)
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "$0")" && pwd)"

# Inside the container "localhost" is the container itself, so map the hostname
# to the Docker host, where kind publishes the Gateway on port 80.
# MSYS_NO_PATHCONV stops Git Bash on Windows from rewriting the /scripts path.
MSYS_NO_PATHCONV=1 docker run --rm -i \
  --add-host shortener.localhost:host-gateway \
  -v "${SCRIPT_DIR}:/scripts:ro" \
  grafana/k6:latest run "$@" /scripts/load-test.js
