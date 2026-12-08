#!/usr/bin/env bash
set -euo pipefail
camera=${1:-/dev/video0}; width=${2:-1280}; height=${3:-720}; fps=${4:-30}; port=${5:-8090}
pid_file=/tmp/fashion-agent-camera-bridge.pid
[[ -e "$camera" ]] || { echo "No host camera at $camera" >&2; exit 2; }
command -v ffmpeg >/dev/null || { echo 'ffmpeg is required on the camera host' >&2; exit 2; }
if [[ -s "$pid_file" ]] && kill -0 "$(<"$pid_file")" 2>/dev/null; then echo "bridge already running PID $(<"$pid_file")"; exit 0; fi
ffmpeg -hide_banner -loglevel warning -f v4l2 -framerate "$fps" -video_size "${width}x${height}" -i "$camera" -an -c:v mjpeg -q:v 5 -f mpjpeg -listen 1 "http://0.0.0.0:${port}/camera.mjpg" &
echo $! > "$pid_file"
echo "Live bridge PID $!; DevKit URL: http://192.168.1.10:${port}/camera.mjpg"
