#!/usr/bin/env bash
# Record and render the FactoryFlow demo video on macOS / Linux. Start the app first (./start.sh).
set -euo pipefail
cd "$(dirname "$0")/.."
command -v ffmpeg >/dev/null || { echo "ffmpeg not found (brew install ffmpeg / apt install ffmpeg)"; exit 2; }
./.venv/bin/python scripts/record_demo.py "$@"
ffprobe -v error -show_entries format=duration:stream=codec_name,width,height,r_frame_rate -of compact demo/FactoryFlow_Demo.mp4
