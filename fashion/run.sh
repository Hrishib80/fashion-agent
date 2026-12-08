#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")"
args=("$@"); camera=''; has_bridge=0
for ((i=0;i<${#args[@]};i++)); do
  [[ ${args[$i]} == --camera && $((i+1)) -lt ${#args[@]} ]] && camera=${args[$((i+1))]}
  [[ ${args[$i]} == --bridge-url ]] && has_bridge=1
done
[[ -n "$camera" ]] || { echo 'usage: ./run.sh --camera /dev/video0 [options]' >&2; exit 2; }
if [[ "$camera" == /dev/video* && $has_bridge -eq 0 ]]; then
  ./scripts/start_camera_bridge.sh "$camera"
  args+=(--bridge-url http://192.168.1.10:8090/camera.mjpg)
fi
if declare -F devkit-run >/dev/null; then
  devkit-run run_app.py "${args[@]}"
  exit $?
elif command -v devkit-run >/dev/null; then
  exec devkit-run run_app.py "${args[@]}"
else
  printf -v cwd_q '%q' "$PWD"
  printf -v target_q '%q' 'run_app.py'
  printf -v args_q ' %q' "${args[@]}"
  exec bash -lic "cd $cwd_q; devkit-run $target_q$args_q"
fi
