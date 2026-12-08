#!/usr/bin/env bash
set -euo pipefail
pid_file=/tmp/fashion-agent-camera-bridge.pid
if [[ ! -s "$pid_file" ]]; then echo 'camera bridge is not running'; exit 0; fi
pid=$(<"$pid_file")
if kill -0 "$pid" 2>/dev/null; then kill "$pid"; wait "$pid" 2>/dev/null || true; fi
rm -f "$pid_file"; echo 'camera bridge stopped'
