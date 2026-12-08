#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
for model in models/yolo26m-det-bf16-mla_tess-b1.tar.gz models/retinaface_mobilenet25_mod_0_mpk.tar.gz; do
  [[ -s "$model" ]] && echo "OK $model ($(stat -c%s "$model") bytes)" || { echo "MISSING $model"; exit 2; }
done
bash -lic 'dk shell "test -d /media/nvme/llima/models/Qwen3-VL-4B-Instruct-GPTQ-a16w4 && echo OK Qwen3-VL-4B-Instruct-GPTQ-a16w4 || echo MISSING VLM"'
