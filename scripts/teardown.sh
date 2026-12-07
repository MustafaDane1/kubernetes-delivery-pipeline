#!/usr/bin/env bash
# Deletes the local kind cluster and everything in it (app, database, monitoring data).
# Usage: scripts/teardown.sh
set -euo pipefail

kind delete cluster --name delivery
