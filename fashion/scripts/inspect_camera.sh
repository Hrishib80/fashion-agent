#!/usr/bin/env bash
set -euo pipefail
echo 'HOST CAMERA DEVICES'
ls -l /dev/video* 2>&1 || true
if command -v v4l2-ctl >/dev/null; then
  v4l2-ctl --list-devices || true
  for device in /dev/video*; do
    [[ -e "$device" ]] || continue
    case "$device" in *raw|*out|*meta|*m2m) continue;; esac
    echo "FORMATS: $device"; v4l2-ctl --device="$device" --list-formats-ext || true
  done
else echo 'v4l2-ctl is not installed in this host container'; fi
echo 'MODALIX CAMERA DISCOVERY'
bash -lic 'dk shell "cam -l; v4l2-ctl --list-devices 2>&1"' || true
