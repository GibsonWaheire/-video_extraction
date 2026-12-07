#!/bin/bash
# Run the TikTok video creator using the local venv
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
# Run from /tmp to avoid torch import path conflicts
cd /tmp
exec "$SCRIPT_DIR/venv/bin/python" "$SCRIPT_DIR/make_video.py" "$@"
