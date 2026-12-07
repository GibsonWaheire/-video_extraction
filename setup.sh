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

# Create venv with Python 3.12
if [ ! -d "venv" ]; then
    echo "[2/3] Creating Python 3.12 virtual environment..."
    python3.12 -m venv venv
fi

echo "[3/3] Installing Python dependencies..."
./venv/bin/pip install --upgrade pip -q
./venv/bin/pip install \
    openai-whisper \
    Pillow \
    pydub \
    tqdm \
    tiktoken \
    more-itertools \
    regex \
    numpy \
    --no-deps -q
./venv/bin/pip install torch --index-url https://download.pytorch.org/whl/cpu -q
# TTS (Coqui) — optional, heavier install
read -p "Install Coqui TTS for high-quality voice? (y/N): " install_tts
if [[ "$install_tts" == "y" || "$install_tts" == "Y" ]]; then
    ./venv/bin/pip install TTS -q
    echo "Coqui TTS installed."
else
    ./venv/bin/pip install pyttsx3 -q
    echo "pyttsx3 (basic TTS) installed."
fi

echo ""
echo "=== Setup complete! ==="
echo ""
echo "Usage:"
echo "  ./run.sh --script 'Your script' --title 'My Video'"
echo ""
echo "Put your clips in:  input/clips/"
echo "Put music in:       input/music/"
echo "Output goes to:     output/"
