# Github Url
https://github.com/jvenkat
https://github.com/vamsy-kartikeya



# SiMa.ai Live Fashion Styling Agent v2

This v2 adds Speechmatics voice input/output and an outfit chat while keeping the
camera, Modalix MLA detection, tracking, VLM, and Neat Insight stream independent.
The preserved v1 snapshot is `/workspace/fashion-agent-neat-v1-backup-20260916`.

## v2 setup and run

Create a Speechmatics API key in the portal, then place only the key in the
git-ignored file below. Do not add it to YAML or source control.

```bash
cd /workspace/fashion-agent-neat-v2
cp config/speechmatics.key.example config/speechmatics.key
chmod 600 config/speechmatics.key
# Edit config/speechmatics.key and replace the example with your real key.
```

Start the existing GenAI server in terminal 1:

```bash
cd /workspace/fashion-agent-neat-v2
devkit-run fashion_agent/genai_server.py --config config/app.yaml
```

Start v2 in terminal 2. Use the working RTSP camera address from v1:

```bash
cd /workspace/fashion-agent-neat-v2
./run.sh \
  --camera rtsp://192.168.1.10:8555/camera \
  --width 1280 --height 720 --fps 30 \
  --confidence 0.52 --show-focus-zone
```

Forward port 8012 from your Mac so browser microphone permission works. If VS
Code already forwards the port, open its forwarded URL. Otherwise run on the Mac:

```bash
ssh -N -L 8012:127.0.0.1:8012 sima@192.168.1.20
```

Open `http://localhost:8012`, select a person, select an occasion, then click
**Confirm & advise**. v2 waits at most 18 seconds for analysis and 9 seconds for
speech delivery, speaks only priorities 1 and 2, and asks whether more detail is
required. Type `more` or say “yes please” to receive the remaining guidance.

The chat accepts typed occasion questions. Its microphone uses a server-issued
60-second Speechmatics realtime token, so the permanent API key never reaches
the browser. If Speechmatics is unavailable, text chat and visual advice remain
operational and the live video pipeline continues.

Python-first live-camera application for Modalix MLA and Neat Insight. It follows the installed single-stream YOLO26 detector, people tracker, RetinaFace, GenAI server, and Insight sender patterns.

## Hardware finding

No host webcam is presently exposed inside this Neat SDK container: `ls /dev/video*` returns no files. On Modalix, `cam -l` reports no libcamera camera; its `/dev/video*raw|out|meta|m2m` entries are ISP nodes, not an attached webcam. Consequently live frames and end-to-end visualization cannot be truthfully verified until a host webcam is connected/passed through.

A webcam attached to the host cannot be opened by a program executing remotely on `192.168.1.20`. `run.sh` therefore starts a live-only HTTP MJPEG bridge on the host and passes that URL to the DevKit. HTTP MJPEG is a supported source in the installed Neat single-stream detector example.

## Models

- Detection: `yolo26m-det-bf16-mla_tess-b1.tar.gz`, official current Neat object detector on Modalix MLA. YOLOv8n was not installed in this SDK/model inventory.
- Face/landmarks: `retinaface_mobilenet25_mod_0_mpk.tar.gz`, official RetinaFace Modalix MLA model with five landmarks.
- VLM: `Qwen3-VL-2B-Instruct-GPTQ-a16w4`, installed at `/media/nvme/llima/models` on the DevKit.
- Tracker: official Neat Apps lightweight greedy IoU people tracker; ByteTrack was not installed.

## 1. Inspect the cameras

```bash
cd /workspace/fashion-agent-neat-v2
./scripts/inspect_camera.sh
```

The host portion must show a real capture node such as `/dev/video0`. If it does not, reconnect/pass the webcam into the SDK container and repeat this command.

## 2. Build and verify assets

```bash
./build.sh
./scripts/inspect_models.sh
```

## 3. Start the VLM

Terminal 1:

```bash
cd /workspace/fashion-agent-neat-v2
devkit-run fashion_agent/genai_server.py --config config/app.yaml
```

Wait until the terminal prints:

```text
added model: Qwen3-VL-2B-Instruct-GPTQ-a16w4
serving GenAI API on http://127.0.0.1:9998
```

The command is a long-running server and will not return to the prompt. Verify readiness from another terminal:

```bash
bash -lic 'dk shell "curl -sS http://127.0.0.1:9998/v1/models"'
```

The 4B variant stalled in `GenAIServer.add_model()` on this 5.8 GiB DevKit, so the validated 2B variant is configured.

## 4. Run from the host camera

Terminal 2:

```bash
cd /workspace/fashion-agent-neat-v2
./run.sh \
  --camera /dev/video0 \
  --width 1280 \
  --height 720 \
  --fps 30 \
  --confidence 0.52 \
  --occasion business-interview \
  --show-focus-zone
```

`run.sh` starts this live bridge automatically:

```text
/dev/video0 -> ffmpeg HTTP MJPEG -> http://192.168.1.10:8090/camera.mjpg -> Modalix
```

You can operate it manually:

```bash
./scripts/start_camera_bridge.sh /dev/video0 1280 720 30 8090

devkit-run run_app.py \
  --camera /dev/video0 \
  --bridge-url http://192.168.1.10:8090/camera.mjpg \
  --occasion wedding
```

Custom occasion:

```bash
./run.sh --camera /dev/video0 --occasion custom \
  --occasion-description 'evening rooftop dinner'
```

A native network camera can bypass the bridge:

```bash
./run.sh --camera 'rtsp://ACTUAL_CAMERA_ADDRESS/ACTUAL_PATH' --occasion restaurant
```

Do not copy placeholders literally.

## 5. View Neat Insight

- Fashion side-panel UI: `http://192.168.1.20:8012`
- Insight UI: `https://192.168.1.10:9900`
- Annotated channel 0 viewer: `https://192.168.1.10:8081/static/viewer.html?mode=light&src=0&max_channels=4`
- Video: H.264 RTP to `192.168.1.10:9000`
- Metadata: UDP JSON to `192.168.1.10:9100`

Check transport after starting:

```bash
curl -k 'https://127.0.0.1:9900/api/ingest/stats?all=1&verbose=1'
```

Channel 0 `rtp.packets_received` and `metadata.messages_received` must increase.

## Selection and analysis

The selected person is chosen in this order: explicit `--selected-track`, UI selection, then the track closest to the frame center. Only the selected person runs RetinaFace and detailed appearance/VLM work. Scene VLM runs periodically and cannot override the chosen occasion. Recommendations are rule-routed and cached.

The app never performs identity recognition or sensitive-attribute inference. Face information is limited to five landmarks, coarse head orientation, visibility, and VLM-visible styling/accessories under a restrictive prompt.

## Stop and rerun

Press Ctrl-C in both DevKit terminals, then stop the host bridge:

```bash
./scripts/stop_camera_bridge.sh
```

Rerun using the command in section 4. No MP4 workflow is used.

## Current verification status

```text
============================================================
SiMa.ai LIVE FASHION STYLING AGENT
============================================================
HOST CAMERA: none exposed in the current SDK container
CAMERA TRANSPORT: host V4L2 -> FFmpeg HTTP MJPEG -> Neat HTTP source
DETECTION MODEL: yolo26m-det-bf16-mla_tess-b1.tar.gz
DETECTION ACCELERATOR: Modalix MLA
TRACKER: Neat Apps lightweight IoU tracker
FACE MODEL: retinaface_mobilenet25_mod_0_mpk.tar.gz
FACE ACCELERATOR: Modalix MLA
VLM: Qwen3-VL-2B-Instruct-GPTQ-a16w4
SELECTED PERSON: assigned from a live track at runtime
OCCASION: selected by --occasion or UI
PROJECT: /workspace/fashion-agent-neat-v2
ENTRY POINT: fashion_agent/main.py
RUN COMMAND: ./run.sh --camera /dev/video0 --occasion business-interview
NEAT INSIGHT URL: https://192.168.1.10:8081/static/viewer.html?mode=light&src=0&max_channels=4
OUTPUT STREAM: H.264 RTP :9000 plus metadata :9100, channel 0
CAMERA STATUS: blocked; no host /dev/video device is exposed
YOLO STATUS: official model present; live inference blocked by missing camera
FACE ANALYSIS STATUS: RetinaFace model executed successfully on Modalix MLA; live face verification blocked by missing camera
FASHION AGENT STATUS: unit-tested; live person/outfit verification blocked by missing camera
NEAT INSIGHT STATUS: service working; live channel awaits application RTP
============================================================

```
