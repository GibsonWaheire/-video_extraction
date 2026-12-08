#!/bin/bash
set -e
SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$SCRIPT_DIR"

echo "=== TikTok Video Creator Setup ==="

# Check ffmpeg
if ! command -v ffmpeg &>/dev/null; then
    echo "[1/3] Installing FFmpeg..."
    brew install ffmpeg
else
    echo "[1/3] FFmpeg already installed: $(ffmpeg -version 2>&1 | head -1)"
fi

# Create venv with Python 3.12 (must use full path — python3.12 resolves to 3.14)
if [ ! -d "venv" ]; then
    echo "[2/3] Creating Python 3.12 virtual environment..."
    /usr/local/bin/python3.12 -m venv venv
fi

echo "[3/3] Installing Python dependencies..."
./venv/bin/pip install --upgrade pip -q
./venv/bin/pip install \
    faster-whisper \
    Pillow \
    pydub \
    tqdm \
    numpy -q

echo ""
echo "=== Setup complete! ==="
echo ""
echo "Usage:"
echo "  ./run.sh --script 'Your script' --title 'My Video'"
echo ""
echo "Put your clips in:  input/clips/"
echo "Put music in:       input/music/"
echo "Output goes to:     output/"
